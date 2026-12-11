import httpx
from app.config import (
    FLOWABLE_REST_CLAVE,
    FLOWABLE_REST_URL,
    FLOWABLE_REST_USUARIO,
)

AUTH = (FLOWABLE_REST_USUARIO, FLOWABLE_REST_CLAVE)
FLOWABLE_BASE_URL = FLOWABLE_REST_URL.rsplit("/process-api", 1)[0]


def autenticar_personal_idm(usuario: str, clave: str) -> dict | None:
    """Valida credenciales de personal contra Flowable IDM y obtiene sus datos y grupos."""
    usuario = usuario.strip()
    if not usuario or not clave:
        return None
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            f"{FLOWABLE_BASE_URL}/app/authentication",
            data={"j_username": usuario, "j_password": clave},
        )
        if resp.status_code in (401, 403):
            return None
        resp.raise_for_status()

        user_resp = client.get(
            f"{FLOWABLE_REST_URL}/identity/users/{usuario}",
            auth=AUTH,
        )
        user_data = user_resp.json() if user_resp.status_code == 200 else {"id": usuario}

        grp_resp = client.get(
            f"{FLOWABLE_REST_URL}/identity/groups",
            auth=AUTH,
            params={"member": usuario, "size": 50},
        )
        grp_resp.raise_for_status()
        grupos = [g["id"] for g in grp_resp.json().get("data", []) if "id" in g]

    return {
        "id": user_data.get("id", usuario),
        "firstName": user_data.get("firstName", ""),
        "lastName": user_data.get("lastName", ""),
        "grupos": grupos,
    }


def listar_tareas_usuario_y_grupo(usuario: str, grupos: list[str]) -> dict:
    """Devuelve tareas asignadas al usuario y tareas sin asignar de sus grupos."""
    with httpx.Client(timeout=10.0) as client:
        resp_asig = client.get(
            f"{FLOWABLE_REST_URL}/runtime/tasks",
            auth=AUTH,
            params={
                "processDefinitionKey": "modelo_gestion",
                "assignee": usuario,
                "size": 100,
            },
        )
        resp_asig.raise_for_status()
        asignadas = resp_asig.json().get("data", [])

        disponibles_map: dict[str, dict] = {}
        for grupo in grupos:
            resp_grp = client.get(
                f"{FLOWABLE_REST_URL}/runtime/tasks",
                auth=AUTH,
                params={
                    "processDefinitionKey": "modelo_gestion",
                    "candidateGroup": grupo,
                    "unassigned": "true",
                    "size": 100,
                },
            )
            resp_grp.raise_for_status()
            for t in resp_grp.json().get("data", []):
                t_copy = dict(t)
                t_copy["candidate_group"] = grupo
                disponibles_map[t["id"]] = t_copy

    return {
        "asignadas": asignadas,
        "disponibles": list(disponibles_map.values()),
    }


def obtener_tarea_con_variables(task_id: str) -> tuple[dict | None, dict]:
    """Obtiene el detalle de una tarea y las variables de su instancia."""
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(
            f"{FLOWABLE_REST_URL}/runtime/tasks/{task_id}",
            auth=AUTH,
        )
        if resp.status_code == 404:
            return None, {}
        resp.raise_for_status()
        tarea = resp.json()

        variables = {}
        pid = tarea.get("processInstanceId")
        if pid:
            var_resp = client.get(
                f"{FLOWABLE_REST_URL}/runtime/process-instances/{pid}/variables",
                auth=AUTH,
            )
            if var_resp.status_code == 200:
                variables = _vars_a_dict(var_resp.json())
        return tarea, variables


def reclamar_tarea(task_id: str, usuario: str) -> dict:
    """Reclama una tarea de grupo candidato para el usuario dado."""
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            f"{FLOWABLE_REST_URL}/runtime/tasks/{task_id}",
            auth=AUTH,
            json={"action": "claim", "assignee": usuario},
        )
        resp.raise_for_status()
    return {"task_id": task_id, "assignee": usuario, "reclamada": True}


def listar_usuarios_grupo(grupo: str) -> list[dict]:
    """Devuelve los usuarios pertenecientes a un grupo de Flowable IDM."""
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(
            f"{FLOWABLE_REST_URL}/identity/users",
            auth=AUTH,
            params={"memberOfGroup": grupo, "size": 50},
        )
        resp.raise_for_status()
        return resp.json().get("data", [])


def iniciar_proceso_curso(
    cupo_estimado: int,
    duracion_horas: int,
    curso_id: int | None = None,
    propuesta_id: int | None = None,
    empresa_id: int | None = None,
    nombre_curso: str | None = None,
    empresa: str | None = None,
) -> dict:
    variables = [
        {"name": "cupo_estimado", "value": cupo_estimado},
        {"name": "duracion_horas", "value": duracion_horas},
        {"name": "plazoRecordatorio", "value": "P5D"},
    ]
    if curso_id is not None:
        variables.append({"name": "curso_id", "value": curso_id})
    if propuesta_id is not None:
        variables.append({"name": "propuesta_id", "value": propuesta_id})
    if empresa_id is not None:
        variables.append({"name": "empresa_id", "value": empresa_id})
    if nombre_curso:
        variables.append({"name": "nombreCurso", "value": nombre_curso})
    if empresa:
        variables.append({"name": "empresa", "value": empresa})

    payload = {
        "processDefinitionKey": "modelo_gestion",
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
    params: dict = {"processDefinitionKey": "modelo_gestion", "size": 100}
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
                "messageEventSubscriptionName": "Cancelacion",
            },
        )
        resp.raise_for_status()
        ejecuciones = resp.json().get("data", [])
        if not ejecuciones:
            raise ValueError(
                "La instancia no esta en etapa de preparacion o ya finalizo."
            )

        exec_id = ejecuciones[0]["id"]
        disparo = client.put(
            f"{FLOWABLE_REST_URL}/runtime/executions/{exec_id}",
            auth=AUTH,
            json={
                "action": "messageEventReceived",
                "messageName": "Cancelacion",
            },
        )
        disparo.raise_for_status()
        return {"process_instance_id": process_instance_id, "cancelacion_enviada": True}


ACTIVIDADES_PREPARACION_LABELS = {
    "Nomina": "Recibir nómina",
    "Lista": "Confeccionar lista definitiva",
    "Material": "Preparar materiales",
    "Activity_12i2hpf": "Evaluar Recursos",
    "Aula": "Reservar aula",
    "Virtual": "Solicitar Aula Virtual",
    "Equipo": "Contratar equipamiento",
}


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
        elif any(k.lower() in ("dictar", "desarrollar") or "desarrollar" in k.lower() for k in todas_activas):
            estado = "en desarrollo"
        elif any(k in ("Activity_1018bdz", "Fecha", "Confirmar") or "espera" in k.lower() for k in todas_activas):
            estado = "confirmado y pendiente de inicio"
        else:
            estado = "en preparación"

        actividades_preparacion = []
        if estado == "en preparación":
            actividades_preparacion = [
                ACTIVIDADES_PREPARACION_LABELS[k]
                for k in sorted(todas_activas)
                if k in ACTIVIDADES_PREPARACION_LABELS
            ]

        return {
            "habilitado": True,
            "estado": estado,
            "actividades_preparacion": actividades_preparacion,
        }
