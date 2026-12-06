# Reglas del proyecto (obligatorias)

## Fuentes de verdad
1. La consigna (PDF) y `aclaraciones_profe.md` mandan sobre todo lo demás.
2. `BACKLOG.md` define qué se hace y quién lo hace. Sin ticket no se trabaja.
3. Si dos fuentes se contradicen, o algo es ambiguo, PARÁ y preguntá. No elijas por tu cuenta.

## Principio central: todo pasa por Flowable
- El estado de cada solicitud/curso vive en Flowable (variables, tareas, historia). Es la única fuente de verdad del proceso.
- La BD `institucion` solo guarda empresas y datos de cursos (nombre, descripción, programa, presupuesto, fechas, informe), vinculados por `process_instance_id`. Ningún estado del proceso se replica ni se calcula fuera de Flowable.
- Backend y sitio son capas finas: consultan e invocan Flowable por su API REST. La lógica de negocio va en el BPMN, el DMN y los listeners, nunca en Python.
- Login de personal: contra Flowable IDM. No se crean cuentas propias del personal.
- Las apps auxiliares actúan sobre las mismas instancias y tareas (REST o API Java según la consigna).
- No se implementan máquinas de estado, colas, caches ni "workarounds" que esquiven el motor.

## Stack cerrado (no se cambia ni se agrega sin aprobación expresa)
- Motor: Flowable UI 6.8.0 (Docker) + Postgres 15
- Extensiones del motor (listeners, delegates): Java 11 + Maven (`motor-flowable/extensiones`)
- Backend + sitio: Python + FastAPI + Jinja2 + HTML con Bootstrap o PicoCSS
- App de materiales: Java 11 + Swing + Flowable Java API
- Simulador de comunicaciones y consultas históricas: scripts Python CLI
- Minería de procesos: PM4Py + Pandas + Graphviz
- Prohibido: Spring Boot, React/Vue/Angular o cualquier SPA, ORMs pesados, Docker Compose con servicios nuevos, librerías nuevas.
- Si creés que hace falta una dependencia: justificá por qué y esperá un OK explícito.

## Control de alcance
- Trabajá UN ticket por vez y solo el que te pida.
- No refactorices, renombres, reorganices ni "mejores" código fuera del ticket.
- No agregues funcionalidades, pantallas, endpoints, tests, logging, CI ni documentación que no estén pedidos.
- Preferí la solución más simple que cumpla el criterio de aceptación.
- Si un ticket necesita más de ~5 archivos nuevos o toca varias épicas, frená y proponé cómo dividirlo.
- No toques archivos de otros integrantes ni los contratos de `BACKLOG.md` (nombres de variables, usuarios, grupos, tareas, endpoints). Si hay que cambiarlos, proponelo y esperá aprobación.

## Anti-invención (lo más importante)
- No inventes endpoints, clases, propiedades ni atributos de Flowable. Verificá contra la documentación oficial de Flowable 6.8 o contra la instancia corriendo (por ejemplo, probando el endpoint real).
- No des nada por funcionando si no lo ejecutaste. Decí explícitamente qué corriste, con qué comando y qué salida obtuviste. Si no pudiste probar algo, decilo.
- Si no sabés algo o no lo podés verificar, respondé "no sé / no lo pude verificar". No rellenes con suposiciones.
- No simules datos, respuestas o resultados para que algo "parezca andar". Los mocks, si la consigna los pide (web service del aula, envío de credenciales), se marcan como tales.
- No inventes requisitos que no estén en la consigna ni en el backlog.

## Forma de trabajo en cada tarea
1. Plan breve: qué vas a hacer, qué archivos tocás, qué criterio de aceptación cumplís. Esperá mi OK antes de escribir código.
2. Implementá solo lo planificado.
3. Verificá ejecutando y mostrá la evidencia.
4. Reportá: qué cambiaste (lista de archivos), cómo probarlo, qué NO hiciste, dudas abiertas.

## Git
- Cada integrante trabaja directamente sobre su rama personal (por ejemplo, `Lautaro`). No commitees ni hagas push directo a `main` o `dev`.
- Commits chicos, con el ID del ticket en el mensaje.
