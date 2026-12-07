from decimal import Decimal
import json
import logging
from pathlib import Path
from typing import Any
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from app.database import (
    autenticar_empresa,
    crear_solicitud_curso,
    crear_solicitud_publica,
    listar_cursos_bd,
    listar_cursos_por_empresa,
    verificar_conexion_bd,
    vincular_process_instance,
)
from app.flowable_client import (
    cancelar_curso_en_flowable,
    completar_tarea,
    iniciar_proceso_curso,
    listar_tareas_pendientes,
    obtener_estado_detallado_curso,
    obtener_estado_instancia,
)
from app.session import crear_cookie_sesion, leer_sesion, limpiar_sesion

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("backend-gestion")

app = FastAPI(title="Backend Gestion de Cursos", version="0.2.0")

APP_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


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


class SolicitudPublicaIn(BaseModel):
    empresa_nombre: str
    contacto_nombre: str
    contacto_email: str
    contacto_telefono: str | None = None
    curso_nombre: str
    descripcion: str
    cantidad_participantes: int = Field(gt=0)
    fechas_preferidas: str


def _procesar_solicitud_publica(datos: SolicitudPublicaIn) -> dict:
    res = crear_solicitud_publica(
        empresa_nombre=datos.empresa_nombre,
        contacto_nombre=datos.contacto_nombre,
        contacto_email=datos.contacto_email,
        contacto_telefono=datos.contacto_telefono,
        curso_nombre=datos.curso_nombre,
        descripcion=datos.descripcion,
        cantidad_participantes=datos.cantidad_participantes,
        fechas_preferidas=datos.fechas_preferidas,
        iniciar_flowable_fn=lambda empresa_id, curso_id, cupo_estimado: iniciar_proceso_curso(
            cupo_estimado=cupo_estimado,
            duracion_horas=0,
            curso_id=curso_id,
            empresa_id=empresa_id,
        ),
    )
    estado = obtener_estado_instancia(res["process_instance_id"])
    no_viable = not estado.get("activa", True)
    return {
        "empresa_id": res["empresa_id"],
        "curso_id": res["curso_id"],
        "process_instance_id": res["process_instance_id"],
        "no_viable": no_viable,
    }


@app.get("/", response_class=HTMLResponse)
def home_solicitud(request: Request):
    return templates.TemplateResponse(
        request,
        "solicitud.html",
        {"sesion": leer_sesion(request), "resultado": None, "error": None},
    )


@app.post("/solicitudes", response_class=HTMLResponse)
def post_solicitud_web(
    request: Request,
    empresa_nombre: str = Form(...),
    contacto_nombre: str = Form(...),
    contacto_email: str = Form(...),
    contacto_telefono: str | None = Form(None),
    curso_nombre: str = Form(...),
    descripcion: str = Form(...),
    cantidad_participantes: int = Form(...),
    fechas_preferidas: str = Form(...),
):
    try:
        datos = SolicitudPublicaIn(
            empresa_nombre=empresa_nombre,
            contacto_nombre=contacto_nombre,
            contacto_email=contacto_email,
            contacto_telefono=contacto_telefono,
            curso_nombre=curso_nombre,
            descripcion=descripcion,
            cantidad_participantes=cantidad_participantes,
            fechas_preferidas=fechas_preferidas,
        )
        resultado = _procesar_solicitud_publica(datos)
        return templates.TemplateResponse(
            request,
            "solicitud.html",
            {"sesion": leer_sesion(request), "resultado": resultado, "error": None},
        )
    except Exception as exc:
        return templates.TemplateResponse(
            request,
            "solicitud.html",
            {
                "sesion": leer_sesion(request),
                "resultado": None,
                "error": f"No se pudo registrar la solicitud: {exc}",
            },
            status_code=400,
        )


@app.post("/api/solicitudes")
def post_solicitud_api(datos: SolicitudPublicaIn):
    try:
        return _procesar_solicitud_publica(datos)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error registrando solicitud: {exc}")


@app.get("/empresa/login", response_class=HTMLResponse)
def get_empresa_login(request: Request):
    sesion = leer_sesion(request)
    if sesion and sesion.get("rol") == "empresa":
        return RedirectResponse(url="/empresa/cursos", status_code=303)
    return templates.TemplateResponse(
        request,
        "empresa_login.html",
        {"sesion": sesion, "error": None},
    )


@app.post("/empresa/login", response_class=HTMLResponse)
def post_empresa_login(
    request: Request,
    usuario: str = Form(...),
    clave: str = Form(...),
):
    empresa = autenticar_empresa(usuario, clave)
    if not empresa:
        return templates.TemplateResponse(
            request,
            "empresa_login.html",
            {"sesion": None, "error": "Usuario o clave inválidos."},
            status_code=401,
        )
    resp = RedirectResponse(url="/empresa/cursos", status_code=303)
    crear_cookie_sesion(
        resp,
        {
            "rol": "empresa",
            "usuario": empresa["usuario"],
            "empresa_id": empresa["id"],
            "empresa_nombre": empresa["nombre"],
        },
    )
    return resp


@app.get("/empresa/logout")
def get_empresa_logout():
    resp = RedirectResponse(url="/empresa/login", status_code=303)
    limpiar_sesion(resp)
    return resp


@app.get("/empresa/cursos", response_class=HTMLResponse)
def get_empresa_cursos(request: Request):
    sesion = leer_sesion(request)
    if not sesion or sesion.get("rol") != "empresa":
        return RedirectResponse(url="/empresa/login", status_code=303)

    cursos_bd = listar_cursos_por_empresa(sesion["empresa_id"])
    cursos_visibles = []
    for c in cursos_bd:
        detalle = obtener_estado_detallado_curso(c["process_instance_id"])
        if detalle.get("habilitado"):
            cursos_visibles.append(
                {
                    **c,
                    "estado": detalle["estado"],
                    "actividades_preparacion": detalle["actividades_preparacion"],
                }
            )

    return templates.TemplateResponse(
        request,
        "empresa_portal.html",
        {
            "sesion": sesion,
            "empresa_nombre": sesion.get("empresa_nombre", "Empresa"),
            "cursos": cursos_visibles,
        },
    )
    return {"recibido": True}
