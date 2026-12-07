\c institucion

BEGIN;

-- 1. Empresas (algunas ya habilitadas con usuario/clave_hash y otras aún sin habilitar)
INSERT INTO empresas (
    nombre,
    contacto_nombre,
    contacto_email,
    contacto_telefono,
    usuario,
    clave_hash
)
VALUES
    ('TecnoSur S.A.', 'Lucia Gomez', 'lgomez@tecnosur.com.ar', '3584112233', 'tecnosur', 'hash_demo_tecnosur'),
    ('AgroNorte SRL', 'Martin Sosa', 'msosa@agronorte.com.ar', '3584223344', 'agronorte', 'hash_demo_agronorte'),
    ('Logistica Pampeana', 'Valeria Ruiz', 'vruiz@logisticapampeana.com', '3584334455', NULL, NULL),
    ('Metalurgica del Centro', 'Diego Paz', 'dpaz@metalcentro.com.ar', NULL, 'metalcentro', 'hash_demo_metalcentro'),
    ('Servicios Digitales Sur', 'Carla Vera', 'cvera@servdigitales.com', '3584556677', NULL, NULL)
ON CONFLICT (usuario) DO NOTHING;

-- 2. Cursos (estado NULL mientras no terminaron; los 5 estados válidos solo al cerrar)
INSERT INTO cursos (
    empresa_id,
    process_instance_id,
    nombre,
    descripcion,
    cantidad_participantes,
    fechas_preferidas,
    programa,
    presupuesto,
    fechas,
    informe_resultados,
    estado
)
SELECT e.id, v.process_instance_id, v.nombre, v.descripcion, v.cantidad_participantes,
       v.fechas_preferidas, v.programa, v.presupuesto, v.fechas, v.informe_resultados, v.estado
FROM (
    VALUES
        ('tecnosur', 'pi-demo-1001', 'BPMN y Flowable Practico', 'Modelado de procesos y reglas DMN', 18, 'Diciembre 2026', 'Mod 1: BPMN, Mod 2: DMN, Mod 3: Integracion', 450000.00, '14/12/2026 al 18/12/2026', NULL, NULL),
        ('agronorte', 'pi-demo-1002', 'Python para Analisis de Datos', 'Pandas y automatizacion de reportes', 12, 'Enero 2027', 'Mod 1: Python, Mod 2: Pandas', 320000.00, '11/01/2027 al 15/01/2027', NULL, NULL),
        ('metalcentro', 'pi-demo-1003', 'Seguridad Informatica Industrial', 'Buenas practicas y control de accesos', 20, 'Febrero 2027', 'Mod 1: Redes, Mod 2: Respuesta a incidentes', 510000.00, '08/02/2027 al 12/02/2027', NULL, NULL),
        ('tecnosur', 'pi-demo-1004', 'SQL y PostgreSQL Avanzado', 'Consultas, indices y administracion', 10, 'Noviembre 2026', 'Mod 1: SQL, Mod 2: Tuning', 280000.00, '02/11/2026 al 06/11/2026', 'Curso completado con 95% de asistencia.', 'finalizado'),
        ('agronorte', 'pi-demo-1005', 'Gestion Agil de Proyectos', 'Scrum y Kanban aplicados a equipos', 14, 'Octubre 2026', 'Mod 1: Agilidad, Mod 2: Tableros', 250000.00, '12/10/2026 al 15/10/2026', NULL, 'cancelado')
) AS v(empresa_usuario, process_instance_id, nombre, descripcion, cantidad_participantes, fechas_preferidas, programa, presupuesto, fechas, informe_resultados, estado)
JOIN empresas e ON e.usuario = v.empresa_usuario
ON CONFLICT (process_instance_id) DO NOTHING;

-- 3. Propuestas (versiones por curso)
INSERT INTO propuestas (
    curso_id,
    version,
    programa,
    presupuesto,
    fechas_propuestas
)
SELECT c.id, v.version, v.programa, v.presupuesto, v.fechas_propuestas
FROM (
    VALUES
        ('pi-demo-1001', 1, 'Mod 1: BPMN, Mod 2: DMN', 480000.00, '14/12/2026 al 18/12/2026'),
        ('pi-demo-1001', 2, 'Mod 1: BPMN, Mod 2: DMN, Mod 3: Integracion', 450000.00, '14/12/2026 al 18/12/2026'),
        ('pi-demo-1002', 1, 'Mod 1: Python, Mod 2: Pandas', 320000.00, '11/01/2027 al 15/01/2027'),
        ('pi-demo-1004', 1, 'Mod 1: SQL, Mod 2: Tuning', 280000.00, '02/11/2026 al 06/11/2026')
) AS v(process_instance_id, version, programa, presupuesto, fechas_propuestas)
JOIN cursos c ON c.process_instance_id = v.process_instance_id
ON CONFLICT (curso_id, version) DO NOTHING;

COMMIT;
```[cite: 1]
