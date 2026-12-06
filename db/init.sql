SELECT 'CREATE DATABASE institucion'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'institucion')\gexec

\c institucion

CREATE TABLE IF NOT EXISTS empresas (
    id SERIAL PRIMARY KEY,
    nombre TEXT NOT NULL,
    contacto_nombre TEXT NOT NULL,
    contacto_email TEXT NOT NULL,
    contacto_telefono TEXT,
    usuario TEXT UNIQUE,
    clave_hash TEXT
);

CREATE TABLE IF NOT EXISTS cursos (
    id SERIAL PRIMARY KEY,
    empresa_id INTEGER NOT NULL REFERENCES empresas(id),
    process_instance_id TEXT UNIQUE,
    nombre TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    cantidad_participantes INTEGER NOT NULL CHECK (cantidad_participantes > 0),
    fechas_preferidas TEXT NOT NULL,
    programa TEXT,
    presupuesto NUMERIC(12, 2) CHECK (presupuesto >= 0),
    fechas TEXT,
    informe_resultados TEXT,
    estado TEXT CHECK (estado IN (
        'finalizado',
        'cancelado',
        'rechazado',
        'cerrado_sin_respuesta',
        'no_viable'
    ))
);

CREATE TABLE IF NOT EXISTS propuestas (
    id SERIAL PRIMARY KEY,
    curso_id INTEGER NOT NULL REFERENCES cursos(id),
    version INTEGER NOT NULL CHECK (version > 0),
    programa TEXT NOT NULL,
    presupuesto NUMERIC(12, 2) NOT NULL CHECK (presupuesto >= 0),
    fechas_propuestas TEXT NOT NULL,
    UNIQUE (curso_id, version)
);
