# Resumen y Cronograma del Proyecto — Organización de Cursos (GyTPN)

El objetivo es automatizar en **Flowable 6.8** el proceso de gestión de capacitaciones solicitadas por empresas, conectando el motor BPMN con una base de datos institucional propia y tres aplicaciones externas.

---

## 1. Flujo del Proceso BPMN

* **Evaluación de viabilidad:** Al recibir una solicitud, una *Decision Task* (DMN) consulta al motor cuántas instancias activas existen (excluyendo la actual y contemplando todas las versiones desplegadas); si hay 5 o más, notifica inviabilidad y termina, y si hay menos de 5, continúa.
* **Negociación y acuerdo:** El jefe administrativo elabora y envía la propuesta (programa, presupuesto y fechas); la empresa puede aceptarla, rechazarla o pedir modificaciones en un ciclo iterativo. Si no responde en 5 días, se envía un recordatorio (máximo 2, reiniciables ante cada nueva versión de propuesta) antes de archivar por falta de respuesta.
* **Preparación en paralelo y compensación:** Tras la aceptación, se habilita el acceso web de la empresa y corren en paralelo tres ramas:
  1. Recibir nómina y confeccionar la lista definitiva.
  2. Preparar materiales didácticos.
  3. Evaluar recursos (aula física, aula virtual y/o equipamiento especial, seleccionando al menos uno).
  
  Si la empresa cancela durante esta etapa, se interrumpe el subproceso y se ejecutan compensaciones únicamente sobre los recursos que finalizaron correctamente.
* **Dictado y cierre:** El jefe docente asigna a uno de los 3 docentes (incluido él mismo), un temporizador dinámico espera hasta la fecha acordada del curso, el docente registra la finalización del dictado, el jefe docente emite el informe de resultados, el jefe administrativo lo envía y archiva el expediente, y finalmente se disparan las compensaciones para liberar los recursos.

---

## 2. Componentes Técnicos a Implementar

### Motor Flowable, Usuarios y Lógica Java
* **Usuarios y grupos:** Configurar 5 usuarios y 2 grupos (`Administracion` con 2 integrantes y `Docentes` con 3, identificando a cada jefe) con el privilegio `access-rest-api`, gestionando tanto tareas asignadas directamente como tareas reclamables por grupo candidato.
* **Clases `JavaDelegate`:** Implementar lógica automática para crear/vincular cuenta de empresa, reservar y liberar aula física (simulando un web service que permita lanzar excepción por falta de aulas), liberar aula virtual y simular notificaciones.
* **Listeners:**
  * `TaskListener` en la creación de *Confeccionar lista definitiva* para asignarla al administrativo con menos tareas asignadas pendientes (sin contar las no reclamadas).
  * `ExecutionListener` al finalizar la instancia para actualizar el estado final del curso en la base de datos institucional (`FINALIZADO`, `CANCELADO`, `RECHAZADO`, `CERRADO_SIN_RESPUESTA` o `NO_VIABLE`).

### Base de Datos Institucional
* Crear un esquema propio en PostgreSQL (`institucion`) para almacenar empresas solicitantes, cuentas de acceso, cursos, presupuestos, fechas e informes, vinculando cada curso con el `process_instance_id` de Flowable, junto con scripts SQL de creación y datos de prueba.

### Aplicaciones Externas
1. **Aplicación 1 — Sitio Web Institucional (API REST de Flowable):**
   * *Sección Pública:* Formulario de alta de solicitud que guarda en BD e inicia la instancia en Flowable.
   * *Portal de Empresas:* Login y consulta exclusiva de sus cursos, estado actual y actividades activas/pendientes dentro de las ramas paralelas de preparación.
   * *Portal de Administración y Docentes:* Bandeja de tareas propias y de grupo (reclamar/completar), formularios con generación de PDF para propuestas e informes, selección de recursos, asignación de docente y registro de fin de dictado.
2. **Aplicación 2 — App Local de Materiales (API Java de Flowable):**
   * Aplicación con interfaz gráfica en Java conectada directamente al `ProcessEngine` / BD PostgreSQL del motor para que un administrativo inicie sesión, consulte, reclame y complete la tarea *Preparar materiales*.
3. **Aplicación 3 — Simulador de Comunicaciones de Empresa (API REST):**
   * Herramienta (con interfaz gráfica o por consola para grupos de hasta 3 personas) que muestra solo las acciones válidas según el estado de la instancia: aceptar propuesta (con fecha), rechazar, pedir modificaciones, enviar nómina o cancelar durante preparación.

### Entregables y Defensa
* Modelo BPMN ejecutable, regla DMN, código fuente de servicios/listeners y de las 3 apps, scripts SQL, instructivo de despliegue, informe breve de decisiones técnicas y demostración en vivo de los 11 escenarios exigidos.

---

## 3. Cronograma de Trabajo por Etapas

| Etapa | Duración estimada | Tareas clave | Entregable / Hito verificable | Estado |
| :--- | :--- | :--- | :--- | :--- |
| **1. Entorno, BD y Usuarios** | Días 1 – 2 | Levantar Flowable 6.8 (Engine, REST API y UI) conectado a PostgreSQL. Crear los 5 usuarios y los grupos `Administracion` y `Docentes`. Diseñar y crear la BD institucional con sus scripts SQL. | Entorno corriendo, usuarios cargados en Flowable IDM y esquema SQL listo. | ✅ Completado |
| **2. Modelado BPMN y Regla DMN** | Días 3 – 5 | Ajustar el diagrama BPMN: eventos de mensaje, subproceso de preparación en paralelo, eventos de compensación, temporizadores dinámicos y regla DMN de viabilidad (`< 5` instancias activas). | Modelo BPMN y tabla DMN desplegados y probados en el motor. | ✅ Completado |
| **3. Componentes Java en el Motor** | Días 6 – 9 | Implementar el `TaskListener` de balanceo de carga, el `ExecutionListener` de cierre en BD y los `JavaDelegate` (cuenta empresa, reserva/liberación de aula física con error BPMN, notificaciones) e inyectar `misclases.jar` en Docker. | Proceso ejecutable de punta a punta con persistencia en BD institucional y manejo de excepciones/compensaciones. | ✅ Completado |
| **4. App 2 (API Java) y App 3 (Simulador REST)** | Días 10 – 12 | Desarrollar la app Java de escritorio para *Preparar materiales* usando `TaskService` e `IdentityService`. Desarrollar el simulador de eventos de empresa enviando mensajes/variables vía REST API según el estado actual. | Ambas aplicaciones auxiliares operando sobre instancias reales del motor. | ⏳ Pendiente |
| **5. Sitio Web Institucional (API REST)** | Días 13 – 18 | Implementar backend/frontend del sitio: formulario público de solicitud, vista de seguimiento paralelo para empresas, bandeja de tareas para Administración y Docentes, generación de PDFs y selección de recursos. | Flujo completo operable desde el sitio web. | ⏳ Pendiente |
| **6. Pruebas de Escenarios e Informe** | Días 19 – 21 | Validar los 11 casos de prueba de la defensa (incluyendo los 2 recordatorios, cancelación con compensación parcial y error por falta de aulas). Redactar el informe técnico breve y los manuales de ejecución. | Paquete completo listo para entregar y guion de demo probado sin fallos. | ⏳ Pendiente |

---

## 4. Checklist de los 11 Escenarios de Demostración (Defensa)

1. [ ] Aceptación de la propuesta y finalización normal del curso, con liberación de recursos.
2. [ ] Solicitud de modificaciones y envío de una nueva propuesta (con reinicio de recordatorios).
3. [ ] Rechazo de la propuesta y archivo de la solicitud.
4. [ ] Cierre por falta de respuesta luego de enviar los 2 recordatorios.
5. [ ] Imposibilidad de continuar por alcanzar el límite de 5 cursos en ejecución.
6. [ ] Cancelación durante la preparación con recursos ya gestionados y ejecución de sus compensaciones.
7. [ ] Falta de aulas disponibles y generación de la excepción BPMN correspondiente.
8. [ ] Asignación directa, reclamo por grupo y finalización de tareas según los responsables definidos (incluyendo balanceo automático).
9. [ ] Registro de una solicitud desde el sitio web e inicio de su instancia vinculada.
10. [ ] Habilitación del acceso de la empresa y consulta exclusiva de sus cursos y estado paralelo.
11. [ ] Preparación de materiales mediante la API Java y simulación de comunicaciones mediante la API REST.