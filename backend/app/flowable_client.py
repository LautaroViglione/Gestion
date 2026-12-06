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
    propuesta_id: int | None = None,
    empresa_id: int | None = None,
) -> dict:
    variables = [
        {"name": "cupo_estimado", "value": cupo_estimado},
        {"name": "duracion_horas", "value": duracion_horas},
    ]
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


def listar_tareas_pendientes(grupo: str | None = None) -> list[dict]:
    params = {"processDefinitionKey": "gestion_cursos", "size": 100}
    if grupo:
        params["candidateGroup"] = grupo

    with httpx.Client(timeout=10.0) as client:
        resp = client.get(
            f"{FLOWABLE_REST_URL}/runtime/tasks",
            auth=AUTH,
            params=params,
        )
        resp.raise_for_status()
        return resp.json().get("data", [])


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
