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
    client.post(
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
    client.post(
        f"{FLOWABLE_URL}/runtime/executions/{execs[0]['id']}",
        json={"action": "signal"},
    ).raise_for_status()


def caso_rechazado(client: httpx.Client) -> str:
    pid = iniciar_instancia(client, {"cupo_estimado": 15, "duracion_horas": 16})
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Propuesta":
            completar_tarea(client, t["id"], "jefe_admin")
    enviar_mensaje(client, pid, "Rechazo")
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Archivar":
            completar_tarea(client, t["id"], "jefe_admin")
    return pid


def caso_cancelado_en_preparacion(client: httpx.Client) -> str:
    pid = iniciar_instancia(client, {"cupo_estimado": 15, "duracion_horas": 16})
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Propuesta":
            completar_tarea(client, t["id"], "jefe_admin")
    enviar_mensaje(client, pid, "Aceptacion", {"fechaCurso": "2026-12-20T09:00:00Z"})
    time.sleep(0.2)
    enviar_mensaje(client, pid, "Cancelacion")
    return pid


def caso_finalizado(client: httpx.Client) -> str:
    pid = iniciar_instancia(client, {"cupo_estimado": 20, "duracion_horas": 24})
    for t in tareas_instancia(client, pid):
        if t["taskDefinitionKey"] == "Propuesta":
            completar_tarea(client, t["id"], "jefe_admin")
    enviar_mensaje(client, pid, "Aceptacion", {"fechaCurso": "2020-01-01T09:00:00Z"})
    time.sleep(0.3)
    senialar_nomina(client, pid)
    for _ in range(10):
        pendientes = tareas_instancia(client, pid)
        if not pendientes:
            break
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
                    client, t["id"], "jefe_docente", {"docenteSeleccionado": "docente_2"}
                )
            elif key == "Dictar":
                completar_tarea(client, t["id"], "docente_2")
            elif key == "Informe":
                completar_tarea(client, t["id"], "jefe_docente")
            elif key == "EnviarInforme":
                completar_tarea(client, t["id"], "jefe_admin")
        time.sleep(0.2)
    return pid


def main() -> None:
    with httpx.Client(auth=AUTH, timeout=15.0) as client:
        print("Rechazado:", caso_rechazado(client))
        print("Cancelado en preparacion:", caso_cancelado_en_preparacion(client))
        print("Finalizado completo:", caso_finalizado(client))


if __name__ == "__main__":
    main()
