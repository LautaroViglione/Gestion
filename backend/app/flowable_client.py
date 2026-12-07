import httpx
from app.config import (
    FLOWABLE_REST_CLAVE,
    FLOWABLE_REST_URL,
    FLOWABLE_REST_USUARIO,
)

AUTH = (FLOWABLE_REST_USUARIO, FLOWABLE_REST_CLAVE)


def iniciar_proceso_curso(
    cupo_estimado: int,
    duracion_horas: int,
    curso_id: int | None = None,
    propuesta_id: int | None = None,
    empresa_id: int | None = None,
) -> dict:
    variables = [
        {"name": "cupo_estimado", "value": cupo_estimado},
        {"name": "duracion_horas", "value": duracion_horas},
    ]
    if curso_id is not None:
        variables.append({"name": "curso_id", "value": curso_id})
    if propuesta_id is not None:
        variables.append({"name": "propuesta_id", "value": propuesta_id})
    if empresa_id is not None:
        variables.append({"name": "empresa_id", "value": empresa_id})

    payload = {
        "processDefinitionKey": "gestion_cursos",
        "variables": variables,
    }
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            f"{FLOWABLE_REST_URL}/runtime/process-instances",
            auth=AUTH,
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()


def listar_tareas_pendientes(
    grupo: str | None = None,
    process_instance_id: str | None = None,
) -> list[dict]:
    params: dict = {"processDefinitionKey": "gestion_cursos", "size": 100}
    if grupo:
        params["candidateGroup"] = grupo
    if process_instance_id:
        params["processInstanceId"] = process_instance_id

    with httpx.Client(timeout=10.0) as client:
        resp = client.get(
            f"{FLOWABLE_REST_URL}/runtime/tasks",
            auth=AUTH,
            params=params,
        )
        resp.raise_for_status()
        return resp.json().get("data", [])


def obtener_estado_instancia(process_instance_id: str) -> dict:
    tareas = listar_tareas_pendientes(process_instance_id=process_instance_id)
    if tareas:
        return {
            "activa": True,
            "tareas_pendientes": [
                {
                    "task_id": t["id"],
                    "task_key": t["taskDefinitionKey"],
                    "nombre": t["name"],
                    "assignee": t.get("assignee"),
                }
                for t in tareas
            ],
        }

    with httpx.Client(timeout=10.0) as client:
        resp = client.get(
            f"{FLOWABLE_REST_URL}/history/historic-process-instances/{process_instance_id}",
            auth=AUTH,
        )
        if resp.status_code == 404:
            return {"activa": False, "tareas_pendientes": [], "end_activity_id": None}
        resp.raise_for_status()
        hist = resp.json()
        return {
            "activa": hist.get("endTime") is None,
            "tareas_pendientes": [],
            "end_activity_id": hist.get("endActivityId"),
            "end_time": hist.get("endTime"),
        }


def completar_tarea(task_id: str, variables: dict | None = None) -> dict:
    flowable_vars = [
        {"name": k, "value": v} for k, v in (variables or {}).items()
    ]
    payload = {"action": "complete", "variables": flowable_vars}
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            f"{FLOWABLE_REST_URL}/runtime/tasks/{task_id}",
            auth=AUTH,
            json=payload,
        )
        resp.raise_for_status()
    return {"task_id": task_id, "completada": True}


def cancelar_curso_en_flowable(process_instance_id: str) -> dict:
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(
            f"{FLOWABLE_REST_URL}/runtime/executions",
            auth=AUTH,
            params={
                "processInstanceId": process_instance_id,
                "messageEventSubscriptionName": "cancelar_curso",
            },
        )
        resp.raise_for_status()
        ejecuciones = resp.json().get("data", [])
        if not ejecuciones:
            raise ValueError(
                "La instancia no esta en etapa de preparacion o ya finalizo."
            )

        exec_id = ejecuciones[0]["id"]
        disparo = client.post(
            f"{FLOWABLE_REST_URL}/runtime/executions/{exec_id}",
            auth=AUTH,
            json={
                "action": "messageEventReceived",
                "messageName": "cancelar_curso",
            },
        )
        disparo.raise_for_status()
        return {"process_instance_id": process_instance_id, "cancelacion_enviada": True}
