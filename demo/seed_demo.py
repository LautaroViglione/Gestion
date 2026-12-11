#!/usr/bin/env python3
"""Carga de datos de demo para modelo_gestion.

Uso (desde la raiz del repo, con el python del venv del backend):
    backend/.venv/bin/python demo/seed_demo.py base
    backend/.venv/bin/python demo/seed_demo.py viabilidad-on
    backend/.venv/bin/python demo/seed_demo.py viabilidad-off
    backend/.venv/bin/python demo/seed_demo.py limpiar

Todo pasa por Flowable (API REST) y por las funciones del backend. Los datos de
demo se reconocen porque sus empresas tienen contacto_email que termina en
@demo.seed; nada mas se toca.
"""
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.config import (  # noqa: E402
    FLOWABLE_REST_CLAVE,
    FLOWABLE_REST_URL,
    FLOWABLE_REST_USUARIO,
)
from app.database import (  # noqa: E402
    crear_solicitud_publica,
    engine,
    guardar_informe_curso,
    guardar_propuesta_curso,
    verificar_conexion_bd,
)
from app.flowable_client import iniciar_proceso_curso  # noqa: E402

DOMINIO = "@demo.seed"
LIMITE_CURSOS = 5

EMPRESAS = [
    ("TecnoSur S.A. (demo)", "Lucia Gomez", "lgomez" + DOMINIO),
    ("AgroNorte SRL (demo)", "Martin Sosa", "msosa" + DOMINIO),
    ("Metalurgica del Centro (demo)", "Diego Paz", "dpaz" + DOMINIO),
]
EMPRESA_RELLENO = ("Relleno viabilidad (demo)", "Demo Relleno", "relleno" + DOMINIO)
PREFIJO_RELLENO = "Relleno viabilidad"

ADMINS = ["jefe_admin", "admin_2"]
NOMINA = "Ana Perez, Luis Gomez, Marta Diaz, Pedro Ruiz"


class Falla(Exception):
    pass


def paso(msg: str) -> None:
    print(f"  - {msg}", flush=True)


def vs(d: dict | None) -> list[dict]:
    return [{"name": k, "value": v} for k, v in (d or {}).items()]


def ayer_iso() -> str:
    return (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


def pausa() -> None:
    time.sleep(random.uniform(0.5, 2.5))


# ---------------------------------------------------------------- Flowable

def cliente() -> httpx.Client:
    return httpx.Client(
        base_url=FLOWABLE_REST_URL,
        auth=(FLOWABLE_REST_USUARIO, FLOWABLE_REST_CLAVE),
        timeout=20.0,
    )


def chequear_entorno(c: httpx.Client) -> None:
    try:
        verificar_conexion_bd()
    except Exception as exc:
        raise Falla(f"No hay conexion a la BD institucion ({exc}). Levanta Docker: docker compose up -d")
    try:
        r = c.get("/repository/process-definitions", params={"key": "modelo_gestion", "latest": "true"})
        r.raise_for_status()
    except httpx.HTTPError as exc:
        raise Falla(f"Flowable no responde ({exc}). Levanta Docker: docker compose up -d")
    if not r.json().get("data"):
        raise Falla("modelo_gestion no esta desplegado en Flowable.")


def activas(c: httpx.Client) -> int:
    r = c.get("/runtime/process-instances", params={"processDefinitionKey": "modelo_gestion", "size": 1000})
    r.raise_for_status()
    ids_activas = {inst["id"] for inst in r.json().get("data", []) if inst.get("id")}
    if not ids_activas:
        return 0
    h = c.get(
        "/history/historic-activity-instances",
        params={"activityId": "Activity_1eg7zcl", "finished": "true", "size": 1000},
    )
    h.raise_for_status()
    ids_habilitadas = {a["processInstanceId"] for a in h.json().get("data", []) if a.get("processInstanceId")}
    return len(ids_activas & ids_habilitadas)


def esperar_tarea(c: httpx.Client, pid: str, key: str, timeout: int = 60) -> dict:
    fin = time.time() + timeout
    while time.time() < fin:
        r = c.get("/runtime/tasks", params={"processInstanceId": pid, "taskDefinitionKey": key, "size": 10})
        r.raise_for_status()
        data = r.json().get("data", [])
        if data:
            return data[0]
        time.sleep(0.5)
    raise Falla(f"La instancia {pid} no llego a la tarea '{key}' en {timeout}s")


def completar(c: httpx.Client, tarea: dict, usuario: str, variables: dict | None = None) -> None:
    if not tarea.get("assignee"):
        c.post(f"/runtime/tasks/{tarea['id']}", json={"action": "claim", "assignee": usuario}).raise_for_status()
    c.post(
        f"/runtime/tasks/{tarea['id']}",
        json={"action": "complete", "variables": vs(variables)},
    ).raise_for_status()


def mensaje(c: httpx.Client, pid: str, nombre: str, variables: dict | None = None, timeout: int = 30) -> None:
    fin = time.time() + timeout
    while time.time() < fin:
        r = c.get(
            "/runtime/executions",
            params={"processInstanceId": pid, "messageEventSubscriptionName": nombre},
        )
        r.raise_for_status()
        data = r.json().get("data", [])
        if data:
            c.put(
                f"/runtime/executions/{data[0]['id']}",
                json={"action": "messageEventReceived", "messageName": nombre, "variables": vs(variables)},
            ).raise_for_status()
            return
        time.sleep(0.5)
    raise Falla(f"La instancia {pid} no esta esperando el mensaje '{nombre}'")


def enviar_nomina(c: httpx.Client, pid: str, timeout: int = 30) -> None:
    fin = time.time() + timeout
    while time.time() < fin:
        r = c.get("/runtime/executions", params={"processInstanceId": pid, "activityId": "Nomina"})
        r.raise_for_status()
        data = r.json().get("data", [])
        if data:
            c.put(
                f"/runtime/executions/{data[0]['id']}",
                json={"action": "signal", "variables": vs({"nominaParticipantes": NOMINA})},
            ).raise_for_status()
            return
        time.sleep(0.5)
    raise Falla(f"La instancia {pid} no esta esperando la nomina")


def esperar_fin(c: httpx.Client, pid: str, timeout: int = 90) -> None:
    """Espera que termine; si aparece la tarea de compensacion 'Liberar Equipamiento', la completa."""
    fin = time.time() + timeout
    while time.time() < fin:
        r = c.get(f"/history/historic-process-instances/{pid}")
        r.raise_for_status()
        if r.json().get("endTime"):
            return
        t = c.get(
            "/runtime/tasks",
            params={"processInstanceId": pid, "taskDefinitionKey": "Activity_1m08pcl"},
        )
        t.raise_for_status()
        for tarea in t.json().get("data", []):
            completar(c, tarea, "admin_2")
        time.sleep(0.5)
    raise Falla(f"La instancia {pid} no termino en {timeout}s")


def resultado(c: httpx.Client, pid: str) -> str:
    r = c.get(
        "/history/historic-variable-instances",
        params={"processInstanceId": pid, "variableName": "resultadoProceso"},
    )
    r.raise_for_status()
    data = r.json().get("data", [])
    return str(data[0]["variable"]["value"]) if data else "(sin resultado)"


def borrar_instancia(c: httpx.Client, pid: str) -> None:
    for ruta in (f"/runtime/process-instances/{pid}", f"/history/historic-process-instances/{pid}"):
        r = c.delete(ruta)
        if r.status_code not in (200, 204, 404):
            r.raise_for_status()


# ---------------------------------------------------------------- Pasos del proceso

def crear_instancia(c: httpx.Client, empresa: tuple, nombre: str, cupo: int = 15) -> dict:
    nom, contacto, email = empresa
    res = crear_solicitud_publica(
        empresa_nombre=nom,
        contacto_nombre=contacto,
        contacto_email=email,
        contacto_telefono=None,
        curso_nombre=nombre,
        descripcion=f"Curso de demo: {nombre}",
        cantidad_participantes=cupo,
        fechas_preferidas="Proximo mes",
        iniciar_flowable_fn=lambda empresa_id, curso_id, cupo_estimado: iniciar_proceso_curso(
            cupo_estimado=cupo_estimado, duracion_horas=0, curso_id=curso_id, empresa_id=empresa_id
        ),
    )
    inst = {"pid": res["process_instance_id"], "curso_id": res["curso_id"], "nombre": nombre}
    r = c.get("/runtime/tasks", params={"processInstanceId": inst["pid"], "taskDefinitionKey": "Propuesta"})
    r.raise_for_status()
    if not r.json().get("data"):
        raise Falla(f"'{nombre}' quedo NO_VIABLE (hay demasiadas instancias activas). Usa limpiar o terminalas.")
    return inst


def enviar_propuesta(c: httpx.Client, inst: dict, plazo: str | None = None, revision: bool = False) -> None:
    tarea = esperar_tarea(c, inst["pid"], "Revisar" if revision else "Propuesta")
    programa = f"Modulo 1: fundamentos. Modulo 2: practica. Modulo 3: cierre. ({inst['nombre']})"
    if revision:
        programa += " Version ajustada."
    presupuesto = Decimal(random.choice([380000, 450000, 520000, 610000]))
    fechas = "Semana del 14/12/2026"
    prop = guardar_propuesta_curso(inst["curso_id"], programa, presupuesto, fechas)
    variables = {
        "programa": programa,
        "presupuesto": float(presupuesto),
        "fechasPropuestas": fechas,
        "versionPropuesta": prop["version"],
    }
    if plazo:
        variables["plazoRecordatorio"] = plazo
    completar(c, tarea, "jefe_admin", variables)


def aceptar(c: httpx.Client, inst: dict) -> None:
    mensaje(c, inst["pid"], "Aceptacion", {"fechaCurso": ayer_iso()})


def recursos(c: httpx.Client, pid: str, aula: bool, plat: bool, equip: bool, usuario: str) -> None:
    tarea = esperar_tarea(c, pid, "Activity_12i2hpf")
    completar(
        c,
        tarea,
        usuario,
        {"requiereAula": aula, "requierePlataforma": plat, "requiereEquipamiento": equip},
    )
    if plat:
        completar(c, esperar_tarea(c, pid, "Virtual"), usuario)
    if equip:
        completar(c, esperar_tarea(c, pid, "Equipo"), usuario)


def material(c: httpx.Client, pid: str, usuario: str) -> None:
    completar(c, esperar_tarea(c, pid, "Material"), usuario)


def lista(c: httpx.Client, pid: str) -> None:
    enviar_nomina(c, pid)
    completar(c, esperar_tarea(c, pid, "Lista"), "admin_2", {"listaDefinitiva": NOMINA})


def preparacion_completa(c: httpx.Client, pid: str, rec: tuple, usuario: str) -> None:
    recursos(c, pid, *rec, usuario)
    pausa()
    material(c, pid, usuario)
    pausa()
    lista(c, pid)


def elegir_docente(c: httpx.Client, pid: str, docente: str) -> None:
    tarea = esperar_tarea(c, pid, "Activity_1018bdz", timeout=90)
    completar(c, tarea, "jefe_docente", {"docenteSeleccionado": docente})


def dictar_e_informar(c: httpx.Client, inst: dict, docente: str) -> None:
    pid = inst["pid"]
    completar(c, esperar_tarea(c, pid, "Dictar", timeout=90), docente)
    informe = f"Curso '{inst['nombre']}' dictado. Asistencia alta y objetivos cumplidos."
    guardar_informe_curso(inst["curso_id"], informe)
    completar(c, esperar_tarea(c, pid, "Informe"), "jefe_docente", {"informeResultados": informe})
    completar(c, esperar_tarea(c, pid, "EnviarInforme"), "jefe_admin")
    esperar_fin(c, pid)


# ---------------------------------------------------------------- Escenarios

def caso_rechazado(c, empresa, nombre) -> dict:
    inst = crear_instancia(c, empresa, nombre)
    enviar_propuesta(c, inst)
    mensaje(c, inst["pid"], "Rechazo")
    completar(c, esperar_tarea(c, inst["pid"], "Archivar"), "jefe_admin")
    esperar_fin(c, inst["pid"])
    return inst


def caso_cancelado(c, empresa, nombre) -> dict:
    inst = crear_instancia(c, empresa, nombre)
    enviar_propuesta(c, inst)
    aceptar(c, inst)
    recursos(c, inst["pid"], True, True, True, random.choice(ADMINS))
    pausa()
    mensaje(c, inst["pid"], "Cancelacion")
    esperar_fin(c, inst["pid"])
    return inst


def caso_finalizado(c, empresa, nombre, docente, rec, con_modificacion=False) -> dict:
    inst = crear_instancia(c, empresa, nombre, cupo=random.choice([12, 18, 25]))
    enviar_propuesta(c, inst)
    if con_modificacion:
        mensaje(c, inst["pid"], "Solicitud de modificaciones", {"observaciones": "Reducir la carga horaria del modulo 2."})
        enviar_propuesta(c, inst, revision=True)
    aceptar(c, inst)
    preparacion_completa(c, inst["pid"], rec, random.choice(ADMINS))
    elegir_docente(c, inst["pid"], docente)
    dictar_e_informar(c, inst, docente)
    return inst


# ---------------------------------------------------------------- Subcomandos

def cmd_base(c: httpx.Client) -> None:
    if activas(c) > 1:
        raise Falla("Hay instancias activas de modelo_gestion. Corre limpiar (o termina esas instancias) antes de cargar la base.")
    with engine.connect() as conn:
        ya = conn.execute(text("SELECT COUNT(*) FROM empresas WHERE contacto_email LIKE :d"), {"d": "%" + DOMINIO}).scalar_one()
    if ya:
        raise Falla("Ya hay datos de demo cargados. Corre limpiar primero.")

    e1, e2, e3 = EMPRESAS
    terminadas: list[dict] = []

    print("Cerrados por falta de respuesta (timer corto, corren en segundo plano)...")
    sin_resp = []
    for i, emp in enumerate([e1, e2], 1):
        inst = crear_instancia(c, emp, f"Cierre por falta de respuesta {i}")
        enviar_propuesta(c, inst, plazo="PT5S")
        sin_resp.append(inst)
        paso(inst["nombre"])

    print("Rechazados...")
    for i, emp in enumerate([e1, e3], 1):
        terminadas.append(caso_rechazado(c, emp, f"Curso rechazado {i}"))
        paso(f"Curso rechazado {i}")

    print("Cancelados en preparacion (con compensaciones)...")
    for i, emp in enumerate([e2, e3], 1):
        terminadas.append(caso_cancelado(c, emp, f"Curso cancelado {i}"))
        paso(f"Curso cancelado {i}")

    print("Finalizados...")
    plan = [
        (e1, "Excel para administracion", "docente_2", (True, True, False), False),
        (e2, "Agricultura de precision", "docente_3", (False, True, False), True),
        (e3, "Seguridad e higiene industrial", "docente_2", (True, False, True), False),
        (e1, "Liderazgo de equipos", "docente_3", (True, True, True), False),
    ]
    for emp, nombre, docente, rec, mod in plan:
        terminadas.append(caso_finalizado(c, emp, nombre, docente, rec, mod))
        paso(nombre + (" (con modificaciones previas)" if mod else ""))

    print("Esperando los cierres por falta de respuesta (3 timers de 5s)...")
    for inst in sin_resp:
        completar(c, esperar_tarea(c, inst["pid"], "Archivar", timeout=120), "jefe_admin")
        esperar_fin(c, inst["pid"])
        terminadas.append(inst)
        paso(inst["nombre"])

    print("Dejando instancias activas para la demo en vivo...")
    a = crear_instancia(c, e1, "DEMO A - preparacion en curso")
    enviar_propuesta(c, a)
    aceptar(c, a)
    recursos(c, a["pid"], True, True, False, "jefe_admin")
    paso("DEMO A: aula y plataforma ya gestionadas; nomina y materiales pendientes (escenarios 6, 8 y 11)")

    b = crear_instancia(c, e2, "DEMO B - sin aulas disponibles")
    enviar_propuesta(c, b)
    aceptar(c, b)
    c.post(
        f"/runtime/process-instances/{b['pid']}/variables",
        json=[{"name": "simularSinAulas", "value": True, "type": "boolean"}],
    ).raise_for_status()
    esperar_tarea(c, b["pid"], "Activity_12i2hpf")
    paso("DEMO B: 'Evaluar Recursos' pendiente con simularSinAulas=true (escenario 7: pedir aula fisica)")

    d = crear_instancia(c, e3, "DEMO C - falta definir docente")
    enviar_propuesta(c, d)
    aceptar(c, d)
    preparacion_completa(c, d["pid"], (False, True, True), "admin_2")
    esperar_tarea(c, d["pid"], "Activity_1018bdz", timeout=90)
    paso("DEMO C: preparacion completa; 'Definir docente' pendiente (escenario 8 docentes)")

    print("\nResultados de las instancias terminadas:")
    conteo: dict[str, int] = {}
    for inst in terminadas:
        res = resultado(c, inst["pid"])
        conteo[res] = conteo.get(res, 0) + 1
    for k, v in sorted(conteo.items()):
        print(f"  {k}: {v}")
    print(f"\nInstancias activas ahora: {activas(c)}")

    with engine.connect() as conn:
        filas = conn.execute(
            text("SELECT nombre, usuario, clave_hash FROM empresas WHERE contacto_email LIKE :d ORDER BY id"),
            {"d": "%" + DOMINIO},
        ).fetchall()
    print("\nLogin de empresas (sitio web) con acceso ya habilitado:")
    for nombre, usuario, clave in filas:
        if usuario:
            print(f"  {nombre}: usuario {usuario} / clave {clave}")
    print("\nPersonal: jefe_admin, admin_2, jefe_docente, docente_2, docente_3 (clave segun crear_usuarios.sh)")


def cmd_viabilidad_on(c: httpx.Client) -> None:
    n = activas(c)
    if n >= LIMITE_CURSOS:
        print(f"Ya hay {n} instancias activas (limite {LIMITE_CURSOS}). No se crea ninguna.")
    else:
        sufijo = int(time.time()) % 10000
        for i in range(LIMITE_CURSOS - n):
            inst = crear_instancia(c, EMPRESA_RELLENO, f"{PREFIJO_RELLENO} {sufijo}-{i + 1}")
            enviar_propuesta(c, inst)
            aceptar(c, inst)
            paso(inst["nombre"])
    print(f"\nInstancias activas: {activas(c)}")
    print("Ahora registra una solicitud nueva desde el sitio: debe quedar NO_VIABLE (escenario 5).")


def borrar_demo(c: httpx.Client, solo_relleno: bool) -> None:
    cond = "e.contacto_email LIKE :dom"
    params: dict = {"dom": "%" + DOMINIO}
    if solo_relleno:
        cond += " AND c.nombre LIKE :pref"
        params["pref"] = PREFIJO_RELLENO + "%"
    with engine.connect() as conn:
        filas = conn.execute(
            text(f"SELECT c.id, c.process_instance_id FROM cursos c JOIN empresas e ON e.id = c.empresa_id WHERE {cond}"),
            params,
        ).fetchall()
    for _, pid in filas:
        if pid:
            borrar_instancia(c, pid)
    ids = [f[0] for f in filas]
    with engine.begin() as conn:
        if ids:
            conn.execute(text("DELETE FROM propuestas WHERE curso_id = ANY(:ids)"), {"ids": ids})
            conn.execute(text("DELETE FROM cursos WHERE id = ANY(:ids)"), {"ids": ids})
        conn.execute(
            text(
                "DELETE FROM empresas e WHERE e.contacto_email LIKE :dom "
                "AND NOT EXISTS (SELECT 1 FROM cursos c WHERE c.empresa_id = e.id)"
            ),
            {"dom": "%" + DOMINIO},
        )
    print(f"Se borraron {len(ids)} cursos de demo (instancias de Flowable, historia y filas de la BD).")


def cmd_viabilidad_off(c: httpx.Client) -> None:
    borrar_demo(c, solo_relleno=True)
    print(f"Instancias activas: {activas(c)}")


def cmd_limpiar(c: httpx.Client) -> None:
    print("Esto borra TODOS los datos de demo (empresas @demo.seed, sus cursos e instancias, incluida la historia).")
    if input("Escribi SI para continuar: ").strip() != "SI":
        print("Cancelado, no se borro nada.")
        return
    borrar_demo(c, solo_relleno=False)


COMANDOS = {
    "base": cmd_base,
    "viabilidad-on": cmd_viabilidad_on,
    "viabilidad-off": cmd_viabilidad_off,
    "limpiar": cmd_limpiar,
}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in COMANDOS:
        print(__doc__)
        return 2
    try:
        with cliente() as c:
            chequear_entorno(c)
            COMANDOS[sys.argv[1]](c)
    except Falla as exc:
        print(f"\nERROR: {exc}")
        return 1
    except httpx.HTTPStatusError as exc:
        print(f"\nERROR HTTP {exc.response.status_code} en {exc.request.method} {exc.request.url}: {exc.response.text[:300]}")
        return 1
    print("\nListo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
