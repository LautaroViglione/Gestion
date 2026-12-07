# Informe de Implementación — Gestión de Cursos

## 1. Modelo de Proceso (BPMN) y Regla de Decisión (DMN)
- **Proceso ejecutable:** `modelo_gestion` (`motor-flowable/bpmn/modelo.bpmn20.xml`).
- **Tabla DMN:** `viabilidad_curso` (`motor-flowable/dmn/viabilidad_curso.dmn`), evaluada en `Activity_1xw400l` (*Evaluar Viabilidad*).
- **Variables principales:** `cantidadCursosActivos`, `esViable`, `recordatorios`, `fechaCurso`, `requiereAula`, `requierePlataforma`, `requiereEquipamiento`, `simularSinAulas`, `docenteSeleccionado` y `resultadoProceso` (`NO_VIABLE`, `RECHAZADO`, `CERRADO_SIN_RESPUESTA`, `CANCELADO`, `FINALIZADO`).

## 2. Extensiones Java y Persistencia
- **Listeners y delegates (`motor-flowable/extensiones/`):** `ContarInstanciasListener`, `AsignarTarea`, `HabilitarAccesoEmpresaDelegate`, `ReservarAulaDelegate`, `LiberarAulaDelegate`, `LiberarAulaVirtualDelegate`, `NotificacionSimpleDelegate` y `FinProcesoListener`.
- **Base de datos (`institucion`):** el estado de ejecución del proceso reside en Flowable, mientras que la base `institucion` (`db/init.sql`) almacena las entidades de dominio y habilita el acceso de la empresa al aceptarse una propuesta.

## 3. Consultas Históricas (`consultas-historicas/consultas.py`)
- **4.3.1 Resultados de solicitudes:** cantidad y porcentaje de instancias finalizadas por resultado.
- **4.3.2 Preparación paralela:** duración promedio (en segundos) de `inscripciones`, `materiales` y `recursos` en instancias que completaron `Preparar` (`endTime` presente) sin cancelación.
- **4.3.3 Distribución de tareas:** cantidad de tareas humanas completadas por usuario.
