from decimal import Decimal, InvalidOperation
import json
import logging
from pathlib import Path
from typing import Any
from fastapi import FastAPI, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from app.database import (
    autenticar_empresa,
    crear_solicitud_curso,
    crear_solicitud_publica,
    guardar_informe_curso,
    guardar_propuesta_curso,
    listar_cursos_bd,
    listar_cursos_por_empresa,
    obtener_curso_por_id,
    obtener_curso_por_pid,
    obtener_ultima_propuesta,
    verificar_conexion_bd,
    vincular_process_instance,
)
from app.pdf_utils import generar_pdf_informe, generar_pdf_propuesta
from app.flowable_client import (
    autenticar_personal_idm,
    cancelar_curso_en_flowable,
    completar_tarea,
    iniciar_proceso_curso,
    listar_tareas_pendientes,
    listar_tareas_usuario_y_grupo,
    listar_usuarios_grupo,
    obtener_estado_detallado_curso,
    obtener_estado_instancia,
    obtener_tarea_con_variables,
    reclamar_tarea,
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
            nombre_curso=datos.curso_nombre,
            empresa=datos.empresa_nombre,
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
            nombre_curso=datos.curso_nombre,
            empresa=datos.empresa_nombre,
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


def _requerir_personal(request: Request) -> dict | None:
    sesion = leer_sesion(request)
    if not sesion or sesion.get("rol") != "personal":
        return None
    return sesion


@app.get("/personal/login", response_class=HTMLResponse)
def get_personal_login(request: Request):
    sesion = leer_sesion(request)
    if sesion and sesion.get("rol") == "personal":
        return RedirectResponse(url="/personal/tareas", status_code=303)
    return templates.TemplateResponse(
        request,
        "personal_login.html",
        {"sesion": sesion, "error": None},
    )


@app.post("/personal/login", response_class=HTMLResponse)
def post_personal_login(
    request: Request,
    usuario: str = Form(...),
    clave: str = Form(...),
):
    try:
        user_info = autenticar_personal_idm(usuario, clave)
    except Exception as exc:
        return templates.TemplateResponse(
            request,
            "personal_login.html",
            {"sesion": None, "error": f"Error consultando Flowable IDM: {exc}"},
            status_code=502,
        )

    if not user_info:
        return templates.TemplateResponse(
            request,
            "personal_login.html",
            {"sesion": None, "error": "Usuario o contraseña inválidos en Flowable IDM."},
            status_code=401,
        )

    nombre_completo = f"{user_info.get('firstName', '')} {user_info.get('lastName', '')}".strip()
    resp = RedirectResponse(url="/personal/tareas", status_code=303)
    crear_cookie_sesion(
        resp,
        {
            "rol": "personal",
            "usuario": user_info["id"],
            "nombre_completo": nombre_completo or user_info["id"],
            "grupos": user_info.get("grupos", []),
        },
    )
    return resp


@app.get("/personal/logout")
def get_personal_logout():
    resp = RedirectResponse(url="/personal/login", status_code=303)
    limpiar_sesion(resp)
    return resp


@app.get("/personal/tareas", response_class=HTMLResponse)
def get_personal_tareas(
    request: Request,
    msg: str | None = None,
    error: str | None = None,
    pdf_curso_id: int | None = None,
):
    sesion = _requerir_personal(request)
    if not sesion:
        return RedirectResponse(url="/personal/login", status_code=303)

    bandeja = listar_tareas_usuario_y_grupo(sesion["usuario"], sesion.get("grupos", []))
    cursos_cache: dict[str, dict | None] = {}
    for lista in (bandeja["asignadas"], bandeja["disponibles"]):
        for t in lista:
            pid = t.get("processInstanceId")
            if pid and pid not in cursos_cache:
                cursos_cache[pid] = obtener_curso_por_pid(pid)
            t["curso"] = cursos_cache.get(pid)

    return templates.TemplateResponse(
        request,
        "personal_bandeja.html",
        {
            "sesion": sesion,
            "asignadas": bandeja["asignadas"],
            "disponibles": bandeja["disponibles"],
            "msg": msg,
            "error": error,
            "pdf_curso_id": pdf_curso_id,
        },
    )


@app.post("/personal/tareas/{task_id}/reclamar")
def post_reclamar_tarea(request: Request, task_id: str):
    sesion = _requerir_personal(request)
    if not sesion:
        return RedirectResponse(url="/personal/login", status_code=303)

    try:
        reclamar_tarea(task_id, sesion["usuario"])
        return RedirectResponse(url="/personal/tareas?msg=Tarea+reclamada+correctamente", status_code=303)
    except Exception as exc:
        return RedirectResponse(
            url=f"/personal/tareas?error=No+se+pudo+reclamar+la+tarea:+{exc}",
            status_code=303,
        )


@app.get("/personal/tareas/{task_id}", response_class=HTMLResponse)
def get_personal_tarea_detalle(request: Request, task_id: str, error: str | None = None):
    sesion = _requerir_personal(request)
    if not sesion:
        return RedirectResponse(url="/personal/login", status_code=303)

    tarea, variables = obtener_tarea_con_variables(task_id)
    if not tarea:
        return RedirectResponse(url="/personal/tareas?error=La+tarea+no+existe+o+ya+fue+completada", status_code=303)

    if tarea.get("assignee") != sesion["usuario"]:
        return RedirectResponse(
            url="/personal/tareas?error=Debes+reclamar+la+tarea+o+estar+asignado+para+abrirla",
            status_code=303,
        )

    curso = obtener_curso_por_pid(tarea["processInstanceId"]) if tarea.get("processInstanceId") else None
    ultima_propuesta = obtener_ultima_propuesta(curso["id"]) if curso else None
    docentes = (
        listar_usuarios_grupo("docentes")
        if tarea.get("taskDefinitionKey") == "Activity_1018bdz"
        else []
    )
    return templates.TemplateResponse(
        request,
        "personal_tarea.html",
        {
            "sesion": sesion,
            "tarea": tarea,
            "variables": variables,
            "curso": curso,
            "ultima_propuesta": ultima_propuesta,
            "docentes": docentes,
            "error": error,
        },
    )


@app.post("/personal/tareas/{task_id}/completar", response_class=HTMLResponse)
def post_personal_completar_tarea(
    request: Request,
    task_id: str,
    programa: str | None = Form(None),
    presupuesto: str | None = Form(None),
    fechas_propuestas: str | None = Form(None),
    lista_definitiva: str | None = Form(None),
    requiere_aula: str | None = Form(None),
    requiere_plataforma: str | None = Form(None),
    requiere_equipamiento: str | None = Form(None),
    docente_seleccionado: str | None = Form(None),
    informe_resultados: str | None = Form(None),
):
    sesion = _requerir_personal(request)
    if not sesion:
        return RedirectResponse(url="/personal/login", status_code=303)

    tarea, variables = obtener_tarea_con_variables(task_id)
    if not tarea:
        return RedirectResponse(url="/personal/tareas?error=La+tarea+ya+no+esta+pendiente", status_code=303)

    if tarea.get("assignee") != sesion["usuario"]:
        return RedirectResponse(
            url="/personal/tareas?error=Solo+el+usuario+asignado+puede+completar+esta+tarea",
            status_code=303,
        )

    key = tarea.get("taskDefinitionKey")
    vars_salida: dict[str, Any] = {}
    pdf_curso_id: int | None = None

    if key == "Lista":
        if not lista_definitiva or not lista_definitiva.strip():
            curso = obtener_curso_por_pid(tarea["processInstanceId"])
            return templates.TemplateResponse(
                request,
                "personal_tarea.html",
                {
                    "sesion": sesion,
                    "tarea": tarea,
                    "variables": variables,
                    "curso": curso,
                    "ultima_propuesta": None,
                    "error": "Debes ingresar la lista definitiva de participantes.",
                },
                status_code=400,
            )
        vars_salida["listaDefinitiva"] = lista_definitiva.strip()
    elif key == "Activity_12i2hpf":
        aula = requiere_aula == "true"
        plat = requiere_plataforma == "true"
        equip = requiere_equipamiento == "true"
        if not (aula or plat or equip):
            curso = obtener_curso_por_pid(tarea["processInstanceId"])
            return templates.TemplateResponse(
                request,
                "personal_tarea.html",
                {
                    "sesion": sesion,
                    "tarea": tarea,
                    "variables": variables,
                    "curso": curso,
                    "ultima_propuesta": None,
                    "error": "Debes seleccionar al menos un recurso (aula física, aula virtual o equipamiento).",
                },
                status_code=400,
            )
        vars_salida["requiereAula"] = aula
        vars_salida["requierePlataforma"] = plat
        vars_salida["requiereEquipamiento"] = equip
    elif key in ("Propuesta", "Revisar"):
        curso = obtener_curso_por_pid(tarea["processInstanceId"])
        if not curso:
            return RedirectResponse(
                url=f"/personal/tareas/{task_id}?error=No+se+encontro+el+curso+en+BD",
                status_code=303,
            )
        try:
            presup_dec = Decimal((presupuesto or "").strip())
            if presup_dec < 0:
                raise InvalidOperation()
        except Exception:
            ultima_propuesta = obtener_ultima_propuesta(curso["id"])
            return templates.TemplateResponse(
                request,
                "personal_tarea.html",
                {
                    "sesion": sesion,
                    "tarea": tarea,
                    "variables": variables,
                    "curso": curso,
                    "ultima_propuesta": ultima_propuesta,
                    "error": "El presupuesto debe ser un número mayor o igual a 0.",
                },
                status_code=400,
            )
        if not programa or not programa.strip() or not fechas_propuestas or not fechas_propuestas.strip():
            ultima_propuesta = obtener_ultima_propuesta(curso["id"])
            return templates.TemplateResponse(
                request,
                "personal_tarea.html",
                {
                    "sesion": sesion,
                    "tarea": tarea,
                    "variables": variables,
                    "curso": curso,
                    "ultima_propuesta": ultima_propuesta,
                    "error": "Programa y fechas propuestas son obligatorios.",
                },
                status_code=400,
            )

        prop_guardada = guardar_propuesta_curso(
            curso_id=curso["id"],
            programa=programa,
            presupuesto=presup_dec,
            fechas_propuestas=fechas_propuestas,
        )
        pdf_curso_id = curso["id"]
        vars_salida["programa"] = programa.strip()
        vars_salida["presupuesto"] = float(presup_dec)
        vars_salida["fechasPropuestas"] = fechas_propuestas.strip()
        vars_salida["versionPropuesta"] = prop_guardada["version"]
        if not variables.get("plazoRecordatorio"):
            vars_salida["plazoRecordatorio"] = "P5D"
    elif key == "Activity_1018bdz":
        docentes = listar_usuarios_grupo("docentes")
        ids_validos = {d.get("id") for d in docentes}
        elegido = (docente_seleccionado or "").strip()
        if not elegido or elegido not in ids_validos:
            curso = obtener_curso_por_pid(tarea["processInstanceId"])
            return templates.TemplateResponse(
                request,
                "personal_tarea.html",
                {
                    "sesion": sesion,
                    "tarea": tarea,
                    "variables": variables,
                    "curso": curso,
                    "ultima_propuesta": None,
                    "docentes": docentes,
                    "error": "Debes seleccionar un docente válido del equipo docente.",
                },
                status_code=400,
            )
        vars_salida["docenteSeleccionado"] = elegido
    elif key == "Informe":
        if not informe_resultados or not informe_resultados.strip():
            curso = obtener_curso_por_pid(tarea["processInstanceId"])
            return templates.TemplateResponse(
                request,
                "personal_tarea.html",
                {
                    "sesion": sesion,
                    "tarea": tarea,
                    "variables": variables,
                    "curso": curso,
                    "ultima_propuesta": None,
                    "docentes": [],
                    "error": "El informe de resultados no puede estar vacío.",
                },
                status_code=400,
            )
        curso = obtener_curso_por_pid(tarea["processInstanceId"])
        if curso:
            guardar_informe_curso(curso["id"], informe_resultados)
        vars_salida["informeResultados"] = informe_resultados.strip()

    try:
        completar_tarea(task_id=task_id, variables=vars_salida)
        if pdf_curso_id:
            return RedirectResponse(
                url=f"/personal/tareas?msg=Propuesta+guardada+y+enviada&pdf_curso_id={pdf_curso_id}",
                status_code=303,
            )
        return RedirectResponse(url="/personal/tareas?msg=Tarea+completada+correctamente", status_code=303)
    except Exception as exc:
        return RedirectResponse(
            url=f"/personal/tareas/{task_id}?error=Error+al+completar+en+Flowable:+{exc}",
            status_code=303,
        )


@app.get("/personal/cursos/{curso_id}/propuesta.pdf")
def get_propuesta_pdf(request: Request, curso_id: int):
    sesion = _requerir_personal(request)
    if not sesion:
        return RedirectResponse(url="/personal/login", status_code=303)

    curso = obtener_curso_por_id(curso_id)
    propuesta = obtener_ultima_propuesta(curso_id)
    if not curso or not propuesta:
        raise HTTPException(status_code=404, detail="No existe propuesta generada para este curso.")

    pdf_bytes = generar_pdf_propuesta(curso, propuesta)
    filename = f"propuesta_curso_{curso_id}_v{propuesta['version']}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@app.get("/personal/cursos/{curso_id}/informe.pdf")
def get_informe_pdf(request: Request, curso_id: int):
    sesion = _requerir_personal(request)
    if not sesion:
        return RedirectResponse(url="/personal/login", status_code=303)

    curso = obtener_curso_por_id(curso_id)
    if not curso or not curso.get("informe_resultados"):
        raise HTTPException(status_code=404, detail="No existe informe de resultados para este curso.")

    pdf_bytes = generar_pdf_informe(curso, curso["informe_resultados"])
    filename = f"informe_curso_{curso_id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )
