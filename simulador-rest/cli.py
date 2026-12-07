#!/usr/bin/env python3
"""CLI de simulación de comunicaciones de la empresa vía API REST de Flowable (Sección 4.2.2)."""

import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

FLOWABLE_REST_URL = os.environ.get(
    "FLOWABLE_REST_URL", "http://localhost:8080/flowable-ui/process-api"
).rstrip("/")
FLOWABLE_USER = os.environ.get("FLOWABLE_REST_USUARIO", "admin")
FLOWABLE_PASS = os.environ.get("FLOWABLE_REST_CLAVE", "test")
PROCESS_KEY = os.environ.get("PROCESS_DEFINITION_KEY", "modelo_gestion")

MENSAJES_ACUERDO = [
    ("aceptar", "Aceptacion", "Aceptar propuesta (requiere fechaCurso ISO-8601)"),
    ("rechazar", "Rechazo", "Rechazar propuesta"),
    ("modificar", "Solicitud de modificaciones", "Solicitar modificaciones (requiere observaciones)"),
    ("cancelar", "Cancelacion", "Solicitar cancelación durante preparación"),
]


def _auth_header() -> str:
    token = base64.b64encode(f"{FLOWABLE_USER}:{FLOWABLE_PASS}".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


def _request(method: str, path: str, params: dict | None = None, payload: dict | None = None) -> dict | list | None:
    url = f"{FLOWABLE_REST_URL}{path}"
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"

    data = None
    headers = {
        "Authorization": _auth_header(),
        "Accept": "application/json",
    }
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else None
    except urllib.error.HTTPError as err:
        detalle = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {err.code} en {method} {path}: {detalle}") from err
    except urllib.error.URLError as err:
        raise RuntimeError(f"Error de conexión con {FLOWABLE_REST_URL}: {err.reason}") from err


def _paginar(path: str, params: dict | None = None) -> list[dict]:
    resultados: list[dict] = []
    start = 0
    size = 100
    base_params = dict(params or {})

    while True:
        page_params = {**base_params, "start": start, "size": size}
        resp = _request("GET", path, params=page_params)
        if not isinstance(resp, dict):
            break
        data = resp.get("data", [])
        resultados.extend(data)
        total = resp.get("total", len(resultados))
        start += len(data)
        if not data or start >= total:
            break

    return resultados


def listar_instancias_activas() -> list[dict]:
    instancias = _paginar(
        "/runtime/process-instances",
        {"processDefinitionKey": PROCESS_KEY, "includeProcessVariables": "true"},
    )
    filtradas = []
    for inst in instancias:
        vars_map = {v["name"]: v.get("value") for v in inst.get("variables", []) if "name" in v}
        if vars_map.get("resultadoProceso") == "NO_VIABLE":
            continue
        inst["_vars"] = vars_map
        filtradas.append(inst)
    return filtradas


def obtener_acciones_habilitadas(process_instance_id: str) -> list[dict]:
    acciones: list[dict] = []

    for codigo, msg_name, etiqueta in MENSAJES_ACUERDO:
        execs = _paginar(
            "/runtime/executions",
            {
                "processInstanceId": process_instance_id,
                "messageEventSubscriptionName": msg_name,
            },
        )
        if execs:
            acciones.append(
                {
                    "codigo": codigo,
                    "tipo": "message",
                    "messageName": msg_name,
                    "executionId": execs[0]["id"],
                    "etiqueta": etiqueta,
                }
            )

    nomina_execs = _paginar(
        "/runtime/executions",
        {
            "processInstanceId": process_instance_id,
            "activityId": "Nomina",
        },
    )
    if nomina_execs:
        acciones.append(
            {
                "codigo": "nomina",
                "tipo": "signal",
                "executionId": nomina_execs[0]["id"],
                "etiqueta": "Enviar nómina de participantes (lista separada por comas)",
            }
        )

    return acciones


def validar_fecha_iso8601(texto: str) -> bool:
    if not texto or "T" not in texto:
        return False
    normalizada = texto[:-1] + "+00:00" if texto.endswith("Z") else texto
    try:
        datetime.fromisoformat(normalizada)
        return True
    except ValueError:
        return False


def ejecutar_accion(accion: dict) -> None:
    execution_id = accion["executionId"]
    codigo = accion["codigo"]

    if codigo == "aceptar":
        fecha = input("Fecha programada del curso (ISO-8601, ej. 2026-12-20T09:00:00Z): ").strip()
        if not validar_fecha_iso8601(fecha):
            print("Fecha inválida. Debe respetar formato ISO-8601 (ej. 2026-12-20T09:00:00Z).")
            return
        payload = {
            "action": "messageEventReceived",
            "messageName": accion["messageName"],
            "variables": [{"name": "fechaCurso", "value": fecha}],
        }
    elif codigo == "modificar":
        obs = input("Observaciones para la modificación: ").strip()
        if not obs:
            print("Las observaciones no pueden estar vacías.")
            return
        payload = {
            "action": "messageEventReceived",
            "messageName": accion["messageName"],
            "variables": [{"name": "observaciones", "value": obs}],
        }
    elif codigo in ("rechazar", "cancelar"):
        payload = {
            "action": "messageEventReceived",
            "messageName": accion["messageName"],
        }
    elif codigo == "nomina":
        nomina = input("Nómina de participantes (separados por comas): ").strip()
        if not nomina:
            print("La nómina no puede estar vacía.")
            return
        payload = {
            "action": "signal",
            "variables": [{"name": "nominaParticipantes", "value": nomina}],
        }
    else:
        print("Acción desconocida.")
        return

    _request("PUT", f"/runtime/executions/{execution_id}", payload=payload)
    print(f"Acción '{codigo}' ejecutada correctamente sobre ejecución {execution_id}.")


def main() -> int:
    print(f"Simulador de Comunicaciones (Flowable: {FLOWABLE_REST_URL}, proceso: {PROCESS_KEY})")

    while True:
        print("\n--- Instancias activas ---")
        try:
            instancias = listar_instancias_activas()
        except RuntimeError as err:
            print(f"Error: {err}")
            return 1

        if not instancias:
            print("No hay instancias activas disponibles.")
            opcion = input("Presioná Enter para reintentar o 'q' para salir: ").strip().lower()
            if opcion == "q":
                return 0
            continue

        for idx, inst in enumerate(instancias, start=1):
            v = inst["_vars"]
            curso = v.get("nombreCurso") or v.get("curso") or v.get("cursoId") or "-"
            empresa = v.get("empresa") or v.get("empresaId") or "-"
            print(f"  {idx}. ID={inst['id']} | Curso={curso} | Empresa={empresa}")

        sel = input("Elegí una instancia (número, 'r' recargar, 'q' salir): ").strip().lower()
        if sel == "q":
            return 0
        if sel == "r" or not sel:
            continue
        if not sel.isdigit() or not (1 <= int(sel) <= len(instancias)):
            print("Selección inválida.")
            continue

        instancia = instancias[int(sel) - 1]
        pid = instancia["id"]

        try:
            acciones = obtener_acciones_habilitadas(pid)
        except RuntimeError as err:
            print(f"Error consultando acciones: {err}")
            continue

        if not acciones:
            print(f"La instancia {pid} no tiene comunicaciones habilitadas en este momento.")
            continue

        print(f"\nAcciones habilitadas para instancia {pid}:")
        for idx, acc in enumerate(acciones, start=1):
            print(f"  {idx}. {acc['etiqueta']}")

        acc_sel = input("Elegí una acción (número o Enter para volver): ").strip()
        if not acc_sel:
            continue
        if not acc_sel.isdigit() or not (1 <= int(acc_sel) <= len(acciones)):
            print("Acción inválida.")
            continue

        try:
            ejecutar_accion(acciones[int(acc_sel) - 1])
        except RuntimeError as err:
            print(f"Error ejecutando acción: {err}")


if __name__ == "__main__":
    sys.exit(main())
