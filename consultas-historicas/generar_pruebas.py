import os
from pathlib import Path
import time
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
AUTH = (
    os.getenv("FLOWABLE_REST_USUARIO", "admin"),
    os.getenv("FLOWABLE_REST_CLAVE", "test"),
)
PROCESS_KEY = os.getenv("FLOWABLE_PROCESO_CLAVE", "modelo_gestion")


def limpiar_activas(client: httpx.Client) -> None:
    resp = client.get(
        f"{FLOWABLE_URL}/runtime/process-instances",
        params={"processDefinitionKey": PROCESS_KEY, "size": 100},
    )
    resp.raise_for_status()
    for inst in resp.json().get("data", []):
        client.delete(
            f"{FLOWABLE_URL}/runtime/process-instances/{inst['id']}",
            params={"deleteReason": "limpieza_pruebas"},
        ).raise_for_status()


def iniciar_instancia(client: httpx.Client, variables: dict) -> str:
    resp = client.post(
        f"{FLOWABLE_URL}/runtime/process-instances",
        json={
            "processDefinitionKey": PROCESS_KEY,
            "variables": [{"name": k, "value": v} for k, v in variables.items()],
        },
    )
    resp.raise_for_status()
    return resp.json()["id"]


def tareas_instancia(client: httpx.Client, pid: str) -> list[dict]:
    resp = client.get(
        f"{FLOWABLE_URL}/runtime/tasks",
        params={"processInstanceId": pid, "size": 50},
    )
    resp.raise_for_status()
    return resp.json().get("data", [])


def esta_finalizada(client: httpx.Client, pid: str) -> bool:
    resp = client.get(f"{FLOWABLE_URL}/history/historic-process-instances/{pid}")
    resp.raise_for_status()
    return bool(resp.json().get("endTime"))


def completar_tarea(
    client: httpx.Client, task_id: str, assignee: str, variables: dict | None = None
) -> None:
    client.post(
        f"{FLOWABLE_URL}/runtime/tasks/{task_id}",
        json={"action": "claim", "assignee": assignee},
    ).raise_for_status()
    payload = {
        "action": "complete",
        "variables": [{"name": k, "value": v} for k, v in (variables or {}).items()],
    }
    client.post(f"{FLOWABLE_URL}/runtime/tasks/{task_id}", json=payload).raise_for_status()


def enviar_mensaje(
    client: httpx.Client, pid: str, msg_name: str, variables: dict | None = None
) -> None:
    resp = client.get(
        f"{FLOWABLE_URL}/runtime/executions",
        params={"processInstanceId": pid, "messageEventSubscriptionName": msg_name},
    )
    resp.raise_for_status()
    execs = resp.json().get("data", [])
    if not execs:
        raise RuntimeError(f"Sin suscripcion para mensaje '{msg_name}' en {pid}")
    client.put(
        f"{FLOWABLE_URL}/runtime/executions/{execs[0]['id']}",
        json={
            "action": "messageEventReceived",
            "messageName": msg_name,
            "variables": [{"name": k, "value": v} for k, v in (variables or {}).items()],
        },
    ).raise_for_status()


def senialar_nomina(client: httpx.Client, pid: str) -> None:
    resp = client.get(
        f"{FLOWABLE_URL}/runtime/executions",
        params={"processInstanceId": pid, "activityId": "Nomina"},
    )
    resp.raise_for_status()
    execs = resp.json().get("data", [])
    if not execs:
        raise RuntimeError(f"Ejecucion no esta en Nomina para {pid}")
    client.put(
        f"{FLOWABLE_URL}/runtime/executions/{execs[0]['id']}",
        json={"action": "signal"},
    ).raise_for_status()


def caso_no_viable(client: httpx.Client) -> str:
    return iniciar_instancia(client, {"cupo_estimado": 3, "duracion_horas": 12})


def caso_rechazado(client: httpx.Client) -> str:
    pid = iniciar_instancia(client, {"cupo_estimado": 15, "duracion_horas": 16})
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Propuesta":
            completar_tarea(client, t["id"], "jefe_admin")
    enviar_mensaje(client, pid, "Rechazo")
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Archivar":
            completar_tarea(
                client, t["id"], "jefe_admin", {"resultadoProceso": "rechazado"}
            )
    return pid


def caso_cerrado_sin_respuesta(client: httpx.Client) -> str:
    pid = iniciar_instancia(
        client,
        {
            "cupo_estimado": 14,
            "duracion_horas": 16,
            "plazoRecordatorio": "PT1S",
        },
    )
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Propuesta":
            completar_tarea(client, t["id"], "jefe_admin")

    for _ in range(30):
        pendientes = tareas_instancia(client, pid)
        archivar = [t for t in pendientes if t["taskDefinitionKey"] == "Archivar"]
        if archivar:
            completar_tarea(
                client,
                archivar[0]["id"],
                "jefe_admin",
                {"resultadoProceso": "cerrado_sin_respuesta"},
            )
            break
        time.sleep(1.0)
    return pid


def caso_cancelado_en_preparacion(client: httpx.Client) -> str:
    pid = iniciar_instancia(client, {"cupo_estimado": 15, "duracion_horas": 16})
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Propuesta":
            completar_tarea(client, t["id"], "jefe_admin")
    enviar_mensaje(client, pid, "Aceptacion", {"fechaCurso": "2026-12-20T09:00:00Z"})
    time.sleep(0.3)
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Material":
            completar_tarea(client, t["id"], "admin_2")
    enviar_mensaje(client, pid, "Cancelacion")
    for _ in range(25):
        if esta_finalizada(client, pid):
            break
        time.sleep(1.0)
    return pid


def caso_finalizado(client: httpx.Client, docente: str = "docente_2") -> str:
    pid = iniciar_instancia(client, {"cupo_estimado": 20, "duracion_horas": 24})
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Propuesta":
            completar_tarea(client, t["id"], "jefe_admin")
    enviar_mensaje(client, pid, "Aceptacion", {"fechaCurso": "2020-01-01T09:00:00Z"})
    time.sleep(0.3)
    senialar_nomina(client, pid)

    for _ in range(40):
        if esta_finalizada(client, pid):
            break
        pendientes = tareas_instancia(client, pid)
        if not pendientes:
            time.sleep(1.0)
            continue
        for t in pendientes:
            key = t["taskDefinitionKey"]
            if key == "Lista":
                completar_tarea(client, t["id"], "admin_2")
            elif key == "Material":
                completar_tarea(client, t["id"], "admin_2")
            elif key == "Activity_12i2hpf":
                completar_tarea(
                    client,
                    t["id"],
                    "admin_2",
                    {
                        "requiereAula": True,
                        "requierePlataforma": True,
                        "requiereEquipamiento": False,
                        "simularSinAulas": False,
                    },
                )
            elif key == "Virtual":
                completar_tarea(client, t["id"], "admin_2")
            elif key == "Activity_1018bdz":
                completar_tarea(
                    client, t["id"], "jefe_docente", {"docenteSeleccionado": docente}
                )
            elif key == "Dictar":
                completar_tarea(client, t["id"], docente)
            elif key == "Informe":
                completar_tarea(client, t["id"], "jefe_docente")
            elif key == "EnviarInforme":
                completar_tarea(
                    client, t["id"], "jefe_admin", {"resultadoProceso": "finalizado"}
                )
            elif key == "Activity_1m08pcl":
                completar_tarea(client, t["id"], "admin_2")
        time.sleep(0.5)
    return pid


def main() -> None:
    with httpx.Client(auth=AUTH, timeout=20.0) as client:
        limpiar_activas(client)
        for i in range(2):
            print(f"No viable #{i+1}:", caso_no_viable(client))
        for i in range(2):
            print(f"Rechazado #{i+1}:", caso_rechazado(client))
        for i in range(2):
            print(f"Cerrado sin respuesta #{i+1}:", caso_cerrado_sin_respuesta(client))
        for i in range(2):
            print(f"Cancelado #{i+1}:", caso_cancelado_en_preparacion(client))
        for i, doc in enumerate(["docente_2", "docente_1", "docente_2", "docente_1"], 1):
            print(f"Finalizado #{i}:", caso_finalizado(client, docente=doc))


if __name__ == "__main__":
    main()
