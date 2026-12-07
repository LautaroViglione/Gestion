from decimal import Decimal
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def verificar_conexion_bd() -> bool:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return True


def crear_solicitud_curso(
    empresa_nombre: str,
    contacto_nombre: str,
    contacto_email: str,
    contacto_telefono: str | None,
    curso_nombre: str,
    descripcion: str,
    cantidad_participantes: int,
    fechas_preferidas: str,
    programa: str,
    presupuesto: Decimal,
    fechas_propuestas: str,
) -> dict:
    with engine.begin() as conn:
        empresa_row = conn.execute(
            text("SELECT id FROM empresas WHERE contacto_email = :email LIMIT 1"),
            {"email": contacto_email},
        ).fetchone()

        if empresa_row:
            empresa_id = empresa_row[0]
        else:
            empresa_id = conn.execute(
                text(
                    """
                    INSERT INTO empresas (nombre, contacto_nombre, contacto_email, contacto_telefono)
                    VALUES (:nombre, :contacto_nombre, :contacto_email, :contacto_telefono)
                    RETURNING id
                    """
                ),
                {
                    "nombre": empresa_nombre,
                    "contacto_nombre": contacto_nombre,
                    "contacto_email": contacto_email,
                    "contacto_telefono": contacto_telefono,
                },
            ).scalar_one()

        curso_id = conn.execute(
            text(
                """
                INSERT INTO cursos (
                    empresa_id, nombre, descripcion, cantidad_participantes,
                    fechas_preferidas, programa, presupuesto, fechas
                )
                VALUES (
                    :empresa_id, :nombre, :descripcion, :cantidad_participantes,
                    :fechas_preferidas, :programa, :presupuesto, :fechas
                )
                RETURNING id
                """
            ),
            {
                "empresa_id": empresa_id,
                "nombre": curso_nombre,
                "descripcion": descripcion,
                "cantidad_participantes": cantidad_participantes,
                "fechas_preferidas": fechas_preferidas,
                "programa": programa,
                "presupuesto": presupuesto,
                "fechas": fechas_propuestas,
            },
        ).scalar_one()

        propuesta_id = conn.execute(
            text(
                """
                INSERT INTO propuestas (curso_id, version, programa, presupuesto, fechas_propuestas)
                VALUES (:curso_id, 1, :programa, :presupuesto, :fechas_propuestas)
                RETURNING id
                """
            ),
            {
                "curso_id": curso_id,
                "programa": programa,
                "presupuesto": presupuesto,
                "fechas_propuestas": fechas_propuestas,
            },
        ).scalar_one()

    return {
        "empresa_id": empresa_id,
        "curso_id": curso_id,
        "propuesta_id": propuesta_id,
    }


def vincular_process_instance(curso_id: int, process_instance_id: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE cursos
                SET process_instance_id = :pid
                WHERE id = :curso_id
                """
            ),
            {"pid": process_instance_id, "curso_id": curso_id},
        )


def listar_cursos_bd() -> list[dict]:
    with engine.connect() as conn:
        filas = conn.execute(
            text(
                """
                SELECT
                    c.id,
                    c.empresa_id,
                    e.nombre AS empresa_nombre,
                    e.contacto_email,
                    c.process_instance_id,
                    c.nombre,
                    c.descripcion,
                    c.cantidad_participantes,
                    c.fechas_preferidas,
                    c.programa,
                    c.presupuesto,
                    c.fechas,
                    c.informe_resultados
                FROM cursos c
                JOIN empresas e ON e.id = c.empresa_id
                ORDER BY c.id DESC
                """
            )
        ).mappings().all()
        return [dict(f) for f in filas]


def crear_solicitud_publica(
    empresa_nombre: str,
    contacto_nombre: str,
    contacto_email: str,
    contacto_telefono: str | None,
    curso_nombre: str,
    descripcion: str,
    cantidad_participantes: int,
    fechas_preferidas: str,
    iniciar_flowable_fn,
) -> dict:
    """Crea empresa (si no existe) y curso en una transacción atómica.
    Si iniciar_flowable_fn falla, hace rollback automático para no dejar cursos huérfanos.
    """
    with engine.begin() as conn:
        empresa_row = conn.execute(
            text(
                "SELECT id FROM empresas WHERE LOWER(TRIM(nombre)) = LOWER(TRIM(:nombre)) LIMIT 1"
            ),
            {"nombre": empresa_nombre},
        ).fetchone()

        if empresa_row:
            empresa_id = empresa_row[0]
        else:
            empresa_id = conn.execute(
                text(
                    """
                    INSERT INTO empresas (nombre, contacto_nombre, contacto_email, contacto_telefono)
                    VALUES (:nombre, :contacto_nombre, :contacto_email, :contacto_telefono)
                    RETURNING id
                    """
                ),
                {
                    "nombre": empresa_nombre.strip(),
                    "contacto_nombre": contacto_nombre.strip(),
                    "contacto_email": contacto_email.strip(),
                    "contacto_telefono": contacto_telefono.strip() if contacto_telefono else None,
                },
            ).scalar_one()

        curso_id = conn.execute(
            text(
                """
                INSERT INTO cursos (
                    empresa_id, nombre, descripcion, cantidad_participantes, fechas_preferidas
                )
                VALUES (
                    :empresa_id, :nombre, :descripcion, :cantidad_participantes, :fechas_preferidas
                )
                RETURNING id
                """
            ),
            {
                "empresa_id": empresa_id,
                "nombre": curso_nombre.strip(),
                "descripcion": descripcion.strip(),
                "cantidad_participantes": cantidad_participantes,
                "fechas_preferidas": fechas_preferidas.strip(),
            },
        ).scalar_one()

        instancia = iniciar_flowable_fn(
            empresa_id=empresa_id,
            curso_id=curso_id,
            cupo_estimado=cantidad_participantes,
        )
        pid = instancia["id"]

        conn.execute(
            text("UPDATE cursos SET process_instance_id = :pid WHERE id = :curso_id"),
            {"pid": pid, "curso_id": curso_id},
        )

    return {
        "empresa_id": empresa_id,
        "curso_id": curso_id,
        "process_instance_id": pid,
        "instancia": instancia,
    }


def autenticar_empresa(usuario: str, clave: str) -> dict | None:
    """Valida credenciales de empresa contra empresas.usuario y empresas.clave_hash."""
    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT id, nombre, usuario, clave_hash
                FROM empresas
                WHERE usuario = :usuario
                LIMIT 1
                """
            ),
            {"usuario": usuario.strip()},
        ).mappings().first()

    if not row or not row["clave_hash"]:
        return None
    if clave != row["clave_hash"]:
        return None
    return {"id": row["id"], "nombre": row["nombre"], "usuario": row["usuario"]}


def listar_cursos_por_empresa(empresa_id: int) -> list[dict]:
    with engine.connect() as conn:
        filas = conn.execute(
            text(
                """
                SELECT
                    id,
                    empresa_id,
                    process_instance_id,
                    nombre,
                    descripcion,
                    cantidad_participantes,
                    fechas_preferidas,
                    fechas
                FROM cursos
                WHERE empresa_id = :empresa_id
                  AND process_instance_id IS NOT NULL
                ORDER BY id DESC
                """
            ),
            {"empresa_id": empresa_id},
        ).mappings().all()
        return [dict(f) for f in filas]


def obtener_curso_por_pid(process_instance_id: str) -> dict | None:
    """Devuelve los datos del curso y su empresa a partir del process_instance_id."""
    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT
                    c.id,
                    c.empresa_id,
                    e.nombre AS empresa_nombre,
                    e.contacto_nombre,
                    e.contacto_email,
                    c.process_instance_id,
                    c.nombre,
                    c.descripcion,
                    c.cantidad_participantes,
                    c.fechas_preferidas,
                    c.programa,
                    c.presupuesto,
                    c.fechas,
                    c.informe_resultados
                FROM cursos c
                JOIN empresas e ON e.id = c.empresa_id
                WHERE c.process_instance_id = :pid
                LIMIT 1
                """
            ),
            {"pid": process_instance_id},
        ).mappings().first()
        return dict(row) if row else None


def obtener_curso_por_id(curso_id: int) -> dict | None:
    """Devuelve los datos del curso y su empresa a partir del curso_id."""
    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT
                    c.id,
                    c.empresa_id,
                    e.nombre AS empresa_nombre,
                    e.contacto_nombre,
                    e.contacto_email,
                    c.process_instance_id,
                    c.nombre,
                    c.descripcion,
                    c.cantidad_participantes,
                    c.fechas_preferidas,
                    c.programa,
                    c.presupuesto,
                    c.fechas,
                    c.informe_resultados
                FROM cursos c
                JOIN empresas e ON e.id = c.empresa_id
                WHERE c.id = :curso_id
                LIMIT 1
                """
            ),
            {"curso_id": curso_id},
        ).mappings().first()
        return dict(row) if row else None


def guardar_informe_curso(curso_id: int, informe_resultados: str) -> None:
    """Guarda el informe de resultados elaborado por el jefe docente en la tabla cursos."""
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE cursos
                SET informe_resultados = :informe
                WHERE id = :curso_id
                """
            ),
            {"informe": informe_resultados.strip(), "curso_id": curso_id},
        )


def guardar_propuesta_curso(
    curso_id: int,
    programa: str,
    presupuesto: Decimal,
    fechas_propuestas: str,
) -> dict:
    """Actualiza el curso y registra una nueva versión de propuesta en Postgres."""
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE cursos
                SET programa = :programa,
                    presupuesto = :presupuesto,
                    fechas = :fechas
                WHERE id = :curso_id
                """
            ),
            {
                "programa": programa.strip(),
                "presupuesto": presupuesto,
                "fechas": fechas_propuestas.strip(),
                "curso_id": curso_id,
            },
        )
        siguiente_version = conn.execute(
            text("SELECT COALESCE(MAX(version), 0) + 1 FROM propuestas WHERE curso_id = :curso_id"),
            {"curso_id": curso_id},
        ).scalar_one()

        propuesta_id = conn.execute(
            text(
                """
                INSERT INTO propuestas (curso_id, version, programa, presupuesto, fechas_propuestas)
                VALUES (:curso_id, :version, :programa, :presupuesto, :fechas_propuestas)
                RETURNING id
                """
            ),
            {
                "curso_id": curso_id,
                "version": siguiente_version,
                "programa": programa.strip(),
                "presupuesto": presupuesto,
                "fechas_propuestas": fechas_propuestas.strip(),
            },
        ).scalar_one()

    return {"id": propuesta_id, "curso_id": curso_id, "version": siguiente_version}


def obtener_ultima_propuesta(curso_id: int) -> dict | None:
    """Devuelve la última versión de propuesta registrada para un curso."""
    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT id, curso_id, version, programa, presupuesto, fechas_propuestas
                FROM propuestas
                WHERE curso_id = :curso_id
                ORDER BY version DESC
                LIMIT 1
                """
            ),
            {"curso_id": curso_id},
        ).mappings().first()
        return dict(row) if row else None



