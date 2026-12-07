import argparse
from collections import defaultdict
from datetime import datetime
import os
import sys
import httpx

FLOWABLE_URL = os.getenv(
    "FLOWABLE_REST_URL", "http://localhost:8080/flowable-ui/process-api"
)
FLOWABLE_USER = os.getenv("FLOWABLE_REST_USUARIO", "admin")
FLOWABLE_PASS = os.getenv("FLOWABLE_REST_CLAVE", "test")
PROCESS_KEY = os.getenv("FLOWABLE_PROCESO_CLAVE", "gestion_cursos")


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


def consulta_resultados(client: httpx.Client) -> None:
    instancias = get_all(
        client,
        "/history/historic-process-instances",
        {
            "processDefinitionKey": PROCESS_KEY,
            "finished": "true",
            "includeProcessVariables": "true",
        },
    )
    conteo: dict[str, int] = defaultdict(int)
    for inst in instancias:
        var_map = {
            v["name"]: v.get("value")
            for v in inst.get("variables", [])
            if v.get("name")
        }
        raw_res = str(var_map.get("resultadoProceso") or "SIN_CLASIFICAR").lower()
        conteo[raw_res] += 1

    total = len(instancias)
    print("\n=== 4.3.1 RESULTADOS DE SOLICITUDES (INSTANCIAS FINALIZADAS) ===")
    if total == 0:
        print("No hay instancias finalizadas registradas.")
        return
    print(f"{'Resultado':<25} {'Cantidad':>8} {'Porcentaje':>12}")
    print("-" * 48)
    for res, cant in sorted(conteo.items()):
        pct = (cant / total) * 100
        print(f"{res:<25} {cant:>8} {pct:>11.1f}%")
    print("-" * 48)
    print(f"{'TOTAL':<25} {total:>8} {'100.0%':>12}")


def consulta_preparacion_paralela(client: httpx.Client) -> None:
    instancias = get_all(
        client,
        "/history/historic-process-instances",
        {
            "processDefinitionKey": PROCESS_KEY,
            "includeProcessVariables": "true",
        },
    )
    validas: list[str] = []
    for inst in instancias:
        var_map = {
            v["name"]: v.get("value")
            for v in inst.get("variables", [])
            if v.get("name")
        }
        if str(var_map.get("resultadoProceso") or "").upper() == "CANCELADO":
            continue
        acts = get_all(
            client,
            "/history/historic-activity-instances",
            {"processInstanceId": inst["id"]},
        )
        if any(a.get("activityId") == "Event_1g4xmqo" for a in acts):
            continue
        if any(a.get("activityId") == "Preparar" for a in acts):
            validas.append(inst["id"])

    ramas = {
        "inscripciones (Nomina -> Lista)": ["Nomina", "Lista"],
        "materiales (Material)": ["Material"],
        "recursos (Activity_12i2hpf..OrFin)": [
            "Activity_12i2hpf",
            "Aula",
            "Virtual",
            "Equipo",
            "OrFin",
        ],
    }
    acum_seg: dict[str, list[float]] = {k: [] for k in ramas}

    for pid in validas:
        acts = get_all(
            client,
            "/history/historic-activity-instances",
            {"processInstanceId": pid},
        )
        by_id = {a.get("activityId"): a for a in acts if a.get("activityId")}
        for label, keys in ramas.items():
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
                acum_seg[label].append((e_dt - s_dt).total_seconds())

    print(
        f"\n=== 4.3.2 PREPARACION PARALELA (INSTANCIAS VALIDAS SIN CANCELACION: {len(validas)}) ==="
    )
    print(f"{'Rama':<36} {'Muestras':>8} {'Prom. (seg)':>13}")
    print("-" * 60)
    for label, vals in acum_seg.items():
        if vals:
            prom = sum(vals) / len(vals)
            print(f"{label:<36} {len(vals):>8} {prom:>13.2f}")
        else:
            print(f"{label:<36} {0:>8} {'N/A':>13}")


def consulta_distribucion_tareas(client: httpx.Client) -> None:
    tareas = get_all(
        client,
        "/history/historic-task-instances",
        {
            "processDefinitionKey": PROCESS_KEY,
            "finished": "true",
        },
    )
    completadas = [t for t in tareas if t.get("endTime") and not t.get("deleteReason")]
    por_usuario: dict[str, int] = defaultdict(int)
    for t in completadas:
        usuario = t.get("assignee") or "sin_asignar"
        por_usuario[usuario] += 1

    print("\n=== 4.3.3 DISTRIBUCION DE TAREAS COMPLETADAS POR USUARIO ===")
    if not completadas:
        print("No hay tareas completadas registradas.")
        return
    print(f"{'Usuario':<25} {'Tareas completadas':>20}")
    print("-" * 47)
    for usuario, cant in sorted(por_usuario.items()):
        print(f"{usuario:<25} {cant:>20}")
    print("-" * 47)
    print(f"{'TOTAL':<25} {len(completadas):>20}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Consultas historicas Flowable")
    parser.add_argument(
        "consulta",
        nargs="?",
        choices=["all", "resultados", "preparacion", "tareas"],
        default="all",
    )
    args = parser.parse_args()

    with httpx.Client(auth=(FLOWABLE_USER, FLOWABLE_PASS), timeout=15.0) as client:
        try:
            if args.consulta in ("all", "resultados"):
                consulta_resultados(client)
            if args.consulta in ("all", "preparacion"):
                consulta_preparacion_paralela(client)
            if args.consulta in ("all", "tareas"):
                consulta_distribucion_tareas(client)
        except httpx.HTTPError as exc:
            print(f"Error consultando Flowable History API: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
