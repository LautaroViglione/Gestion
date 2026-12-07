from decimal import Decimal
import json
import logging
from typing import Any
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from app.database import (
    crear_solicitud_curso,
    listar_cursos_bd,
    verificar_conexion_bd,
    vincular_process_instance,
)
from app.flowable_client import (
    cancelar_curso_en_flowable,
    completar_tarea,
    iniciar_proceso_curso,
    listar_tareas_pendientes,
    obtener_estado_instancia,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("backend-gestion")

app = FastAPI(title="Backend Gestion de Cursos", version="0.2.0")


class PropuestaIn(BaseModel):
    empresa_nombre: str
    contacto_nombre: str
    contacto_email: str
    contacto_telefono: str | None = None
    curso_nombre: str
    descripcion: str
    cantidad_participantes: int = Field(gt=0)
    duracion_horas: int = Field(gt=0)
    fechas_preferidas: str
    programa: str
    presupuesto: Decimal = Field(ge=0)
    fechas_propuestas: str


class CompletarTareaIn(BaseModel):
    variables: dict[str, Any] = Field(default_factory=dict)


@app.get("/health")
def health():
    bd_ok = verificar_conexion_bd()
    return {"status": "ok", "postgres_institucion": bd_ok}


@app.post("/propuestas")
def crear_propuesta(datos: PropuestaIn):
    try:
        ids = crear_solicitud_curso(
            empresa_nombre=datos.empresa_nombre,
            contacto_nombre=datos.contacto_nombre,
            contacto_email=datos.contacto_email,
            contacto_telefono=datos.contacto_telefono,
            curso_nombre=datos.curso_nombre,
            descripcion=datos.descripcion,
            cantidad_participantes=datos.cantidad_participantes,
            fechas_preferidas=datos.fechas_preferidas,
            programa=datos.programa,
            presupuesto=datos.presupuesto,
            fechas_propuestas=datos.fechas_propuestas,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error guardando en PostgreSQL: {exc}")

    try:
        instancia = iniciar_proceso_curso(
            cupo_estimado=datos.cantidad_participantes,
            duracion_horas=datos.duracion_horas,
            curso_id=ids["curso_id"],
            propuesta_id=ids["propuesta_id"],
            empresa_id=ids["empresa_id"],
        )
        vincular_process_instance(ids["curso_id"], instancia["id"])
        return {
            **ids,
            "process_instance_id": instancia["id"],
            "ended": instancia.get("ended", False),
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error en Flowable: {exc}")


@app.get("/cursos")
def listar_cursos():
    cursos = listar_cursos_bd()
    resultado = []
    for c in cursos:
        item = dict(c)
        if item.get("presupuesto") is not None:
            item["presupuesto"] = float(item["presupuesto"])
        pid = item.get("process_instance_id")
        if pid:
            try:
                item["estado_flowable"] = obtener_estado_instancia(pid)
            except Exception as exc:
                item["estado_flowable"] = {"error": str(exc)}
        else:
            item["estado_flowable"] = None
        resultado.append(item)
    return resultado


@app.get("/tareas")
def obtener_tareas(grupo: str | None = None):
    try:
        tareas = listar_tareas_pendientes(grupo=grupo)
        return [
            {
                "task_id": t["id"],
                "task_key": t["taskDefinitionKey"],
                "nombre": t["name"],
                "process_instance_id": t["processInstanceId"],
                "assignee": t.get("assignee"),
            }
            for t in tareas
        ]
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error consultando tareas: {exc}")


@app.post("/tareas/{task_id}/completar")
def post_completar_tarea(task_id: str, datos: CompletarTareaIn):
    try:
        return completar_tarea(task_id=task_id, variables=datos.variables)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error completando tarea en Flowable: {exc}")


@app.post("/cursos/{process_instance_id}/cancelar")
def cancelar_curso(process_instance_id: str):
    try:
        return cancelar_curso_en_flowable(process_instance_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error cancelando en Flowable: {exc}")


@app.post("/webhooks/flowable")
async def recibir_webhook_flowable(request: Request):
    raw_body = (await request.body()).decode("utf-8", errors="replace")
    try:
        payload = json.loads(raw_body, strict=False)
    except Exception:
        payload = {"raw": raw_body}
    logger.info("[Webhook Flowable] payload recibido: %s", payload)
    return {"recibido": True}
