import argparse
from collections import defaultdict
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import httpx


def cargar_dotenv_si_existe() -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(env_path, override=False)
        return
    except ImportError:
        pass

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


cargar_dotenv_si_existe()

FLOWABLE_URL = os.getenv(
    "FLOWABLE_REST_URL", "http://localhost:8080/flowable-ui/process-api"
)
FLOWABLE_USER = os.getenv("FLOWABLE_REST_USUARIO", "admin")
FLOWABLE_PASS = os.getenv("FLOWABLE_REST_CLAVE", "test")
PROCESS_KEY = os.getenv("FLOWABLE_PROCESO_CLAVE", "modelo_gestion")

RESULTADOS_CANONICOS = [
    "finalizado",
    "cancelado",
    "rechazado",
    "no_viable",
    "cerrado_sin_respuesta",
]


def parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def get_all(client: httpx.Client, path: str, params: dict) -> list[dict]:
    items: list[dict] = []
    start = 0
    size = 100
    while True:
        q = {**params, "start": start, "size": size}
        resp = client.get(f"{FLOWABLE_URL}{path}", params=q)
        resp.raise_for_status()
        data = resp.json()
        batch = data.get("data", [])
        items.extend(batch)
        if len(items) >= data.get("total", len(items)) or not batch:
            break
        start += size
    return items


END_ACTIVITY_MAP = {
    "event_18edb9q": "no_viable",
    "finsincurso": "rechazado",
    "event_0w2kitf": "cancelado",
    "fin": "finalizado",
}


def normalizar_resultado(valor: object, end_activity_id: object = None) -> str:
    if valor:
        return str(valor).strip().lower()
    if end_activity_id:
        clave = str(end_activity_id).strip().lower()
        if clave in END_ACTIVITY_MAP:
            return END_ACTIVITY_MAP[clave]
    return "sin_clasificar"


def consulta_resultados(client: httpx.Client) -> dict:
    instancias = get_all(
        client,
        "/history/historic-process-instances",
        {
            "processDefinitionKey": PROCESS_KEY,
            "finished": "true",
            "includeProcessVariables": "true",
        },
    )
    conteo: dict[str, int] = {k: 0 for k in RESULTADOS_CANONICOS}
    validas = [i for i in instancias if not i.get("deleteReason")]
    for inst in validas:
        var_map = {
            v["name"]: v.get("value")
            for v in inst.get("variables", [])
            if v.get("name")
        }
        res = normalizar_resultado(
            var_map.get("resultadoProceso"), inst.get("endActivityId")
        )
        conteo[res] = conteo.get(res, 0) + 1

    total = len(validas)
    print("\n=== 4.3.1 RESULTADOS DE SOLICITUDES (INSTANCIAS FINALIZADAS) ===")
    if total == 0:
        print("No hay instancias finalizadas registradas en Flowable.")
        return {"total": 0, "conteo": conteo}

    print(f"{'Resultado':<26} {'Cantidad':>8} {'Porcentaje':>12}")
    print("-" * 48)
    for res, cant in sorted(conteo.items()):
        if cant == 0 and res not in RESULTADOS_CANONICOS:
            continue
        pct = (cant / total) * 100
        print(f"{res:<26} {cant:>8} {pct:>11.1f}%")
    print("-" * 48)
    print(f"{'TOTAL':<26} {total:>8} {'100.0%':>12}")
    return {"total": total, "conteo": conteo}


def consulta_preparacion_paralela(client: httpx.Client) -> dict:
    instancias = get_all(
        client,
        "/history/historic-process-instances",
        {
            "processDefinitionKey": PROCESS_KEY,
            "includeProcessVariables": "true",
        },
    )
    validas_acts: dict[str, list[dict]] = {}
    for inst in instancias:
        var_map = {
            v["name"]: v.get("value")
            for v in inst.get("variables", [])
            if v.get("name")
        }
        if inst.get("deleteReason") or normalizar_resultado(var_map.get("resultadoProceso"), inst.get("endActivityId")) == "cancelado":
            continue
        acts = get_all(
            client,
            "/history/historic-activity-instances",
            {"processInstanceId": inst["id"]},
        )
        if any(a.get("activityId") == "Event_1g4xmqo" for a in acts):
            continue
        if any(
            a.get("activityId") == "Preparar" and a.get("endTime")
            for a in acts
        ):
            validas_acts[inst["id"]] = acts

    ramas = {
        "inscripciones": ["Nomina", "Lista"],
        "materiales": ["Material"],
        "recursos": [
            "Activity_12i2hpf",
            "Aula",
            "Virtual",
            "Equipo",
            "OrFin",
        ],
    }
    muestras: dict[str, list[float]] = {k: [] for k in ramas}

    for acts in validas_acts.values():
        by_id = {a.get("activityId"): a for a in acts if a.get("activityId")}
        for rama, keys in ramas.items():
            starts = [
                parse_iso(by_id[k].get("startTime"))
                for k in keys
                if k in by_id and by_id[k].get("startTime")
            ]
            ends = [
                parse_iso(by_id[k].get("endTime"))
                for k in keys
                if k in by_id and by_id[k].get("endTime")
            ]
            s_dt = min([d for d in starts if d], default=None)
            e_dt = max([d for d in ends if d], default=None)
            if s_dt and e_dt and e_dt >= s_dt:
                muestras[rama].append((e_dt - s_dt).total_seconds())

    print(
        f"\n=== 4.3.2 PREPARACION PARALELA (INSTANCIAS COMPLETADAS SIN CANCELACION: {len(validas_acts)}) ==="
    )
    print(f"{'Rama':<20} {'Muestras':>10} {'Promedio (seg)':>16}")
    print("-" * 48)
    promedios: dict[str, float | None] = {}
    for rama, vals in muestras.items():
        if vals:
            prom = round(sum(vals) / len(vals), 2)
            promedios[rama] = prom
            print(f"{rama:<20} {len(vals):>10} {prom:>16.2f}")
        else:
            promedios[rama] = None
            print(f"{rama:<20} {0:>10} {'N/A':>16}")
    return {
        "instancias_validas": len(validas_acts),
        "promedios_seg": promedios,
    }


def consulta_distribucion_tareas(client: httpx.Client) -> dict:
    tareas = get_all(
        client,
        "/history/historic-task-instances",
        {
            "processDefinitionKey": PROCESS_KEY,
            "finished": "true",
        },
    )
    completadas = [
        t for t in tareas if t.get("endTime") and not t.get("deleteReason")
    ]
    por_usuario: dict[str, int] = defaultdict(int)
    for t in completadas:
        usuario = t.get("assignee") or "sin_asignar"
        por_usuario[usuario] += 1

    print("\n=== 4.3.3 DISTRIBUCION DE TAREAS COMPLETADAS POR USUARIO ===")
    if not completadas:
        print("No hay tareas humanas completadas registradas.")
        return {"total": 0, "por_usuario": {}}

    print(f"{'Usuario':<25} {'Tareas completadas':>20}")
    print("-" * 47)
    for usuario, cant in sorted(por_usuario.items()):
        print(f"{usuario:<25} {cant:>20}")
    print("-" * 47)
    print(f"{'TOTAL':<25} {len(completadas):>20}")
    return {"total": len(completadas), "por_usuario": dict(por_usuario)}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Consultas historicas sobre Flowable History API"
    )
    parser.add_argument(
        "consulta",
        nargs="?",
        choices=["all", "resultados", "preparacion", "tareas"],
        default="all",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Imprime tambien un resumen JSON al final",
    )
    args = parser.parse_args()

    resumen: dict[str, object] = {}
    with httpx.Client(
        auth=(FLOWABLE_USER, FLOWABLE_PASS), timeout=15.0
    ) as client:
        try:
            if args.consulta in ("all", "resultados"):
                resumen["resultados"] = consulta_resultados(client)
            if args.consulta in ("all", "preparacion"):
                resumen["preparacion"] = consulta_preparacion_paralela(client)
            if args.consulta in ("all", "tareas"):
                resumen["tareas"] = consulta_distribucion_tareas(client)
        except httpx.HTTPError as exc:
            print(
                f"Error consultando Flowable History API ({FLOWABLE_URL}): {exc}",
                file=sys.stderr,
            )
            return 1

    if args.json:
        print("\n=== RESUMEN JSON ===")
        print(json.dumps(resumen, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
