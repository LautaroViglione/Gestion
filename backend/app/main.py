import json
import logging
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from app.database import verificar_conexion_bd
from app.flowable_client import (
    cancelar_curso_en_flowable,
    iniciar_proceso_curso,
    listar_tareas_pendientes,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("backend-gestion")

app = FastAPI(title="Backend Gestion de Cursos", version="0.1.0")


class PropuestaIn(BaseModel):
    cupo_estimado: int
    duracion_horas: int
    propuesta_id: int | None = None
    empresa_id: int | None = None


@app.get("/health")
def health():
    bd_ok = verificar_conexion_bd()
    return {"status": "ok", "postgres_institucion": bd_ok}


@app.post("/propuestas")
def crear_propuesta(datos: PropuestaIn):
    try:
        instancia = iniciar_proceso_curso(
            cupo_estimado=datos.cupo_estimado,
            duracion_horas=datos.duracion_horas,
            propuesta_id=datos.propuesta_id,
            empresa_id=datos.empresa_id,
        )
        return {
            "process_instance_id": instancia["id"],
            "ended": instancia.get("ended", False),
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error en Flowable: {exc}")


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
