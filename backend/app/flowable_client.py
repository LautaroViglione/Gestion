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
        "processDefinitionKey": "organizacion_cursos",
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
    params: dict = {"processDefinitionKey": "organizacion_cursos", "size": 100}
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


def _vars_a_dict(variables: list[dict] | None) -> dict:
    return {v["name"]: v.get("value") for v in (variables or []) if "name" in v}


def obtener_estado_detallado_curso(process_instance_id: str) -> dict:
    """Consulta en Flowable el estado real de un curso para el Portal Empresas (4.1.2).
    Devuelve habilitado=False si aún no pasó por HabilitarAccesoEmpresaDelegate.
    """
    with httpx.Client(timeout=10.0) as client:
        hist_resp = client.get(
            f"{FLOWABLE_REST_URL}/history/historic-process-instances/{process_instance_id}",
            auth=AUTH,
            params={"includeProcessVariables": "true"},
        )
        if hist_resp.status_code == 404:
            return {"habilitado": False, "estado": None, "actividades_preparacion": []}
        hist_resp.raise_for_status()
        hist = hist_resp.json()
        variables = _vars_a_dict(hist.get("variables"))

        # Si está activa, también consultamos variables en runtime por si aún no se volcaron al histórico
        if hist.get("endTime") is None:
            rt_vars = client.get(
                f"{FLOWABLE_REST_URL}/runtime/process-instances/{process_instance_id}/variables",
                auth=AUTH,
            )
            if rt_vars.status_code == 200:
                variables.update(_vars_a_dict(rt_vars.json()))

        if not variables.get("usuarioEmpresa"):
            return {"habilitado": False, "estado": None, "actividades_preparacion": []}

        # Instancia finalizada
        if hist.get("endTime") is not None:
            resultado = str(variables.get("resultadoProceso", "")).lower()
            end_id = str(hist.get("endActivityId", "")).lower()
            if "cancel" in resultado or "cancel" in end_id:
                estado = "cancelado"
            else:
                estado = "finalizado"
            return {"habilitado": True, "estado": estado, "actividades_preparacion": []}

        # Instancia activa: consultar tareas y ejecuciones activas
        tareas_resp = client.get(
            f"{FLOWABLE_REST_URL}/runtime/tasks",
            auth=AUTH,
            params={"processInstanceId": process_instance_id, "size": 100},
        )
        tareas_resp.raise_for_status()
        tareas = tareas_resp.json().get("data", [])

        exec_resp = client.get(
            f"{FLOWABLE_REST_URL}/runtime/executions",
            auth=AUTH,
            params={"processInstanceId": process_instance_id, "size": 100},
        )
        exec_resp.raise_for_status()
        ejecuciones = exec_resp.json().get("data", [])

        act_ids = {e.get("activityId") for e in ejecuciones if e.get("activityId")}
        task_keys = {t.get("taskDefinitionKey") for t in tareas if t.get("taskDefinitionKey")}
        todas_activas = act_ids | task_keys
        nombres_tareas = [t.get("name") or t.get("taskDefinitionKey") for t in tareas]

        # Mapeo a los 6 estados de la consigna 4.1.2
        if any("informe" in k.lower() for k in todas_activas):
            estado = "en elaboración del informe"
        elif any("desarrollar" in k.lower() for k in todas_activas):
            estado = "en desarrollo"
        elif any("espera" in k.lower() or "inicio" in k.lower() for k in act_ids) and not tareas:
            estado = "confirmado y pendiente de inicio"
        else:
            estado = "en preparación"

        actividades_preparacion = []
        if estado == "en preparación":
            actividades_preparacion = nombres_tareas
            if not actividades_preparacion and act_ids:
                actividades_preparacion = sorted(act_ids)

        return {
            "habilitado": True,
            "estado": estado,
            "actividades_preparacion": actividades_preparacion,
        }
