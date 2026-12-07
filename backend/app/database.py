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
