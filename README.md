# Gestión de Cursos

## Levantar el entorno local

1. Copiar el archivo de variables de entorno de ejemplo en la raíz del proyecto:
   cp .env.example .env

2. Compilar las extensiones Java de Flowable (obligatorio antes del primer docker compose up):
   mvn -f motor-flowable/extensiones/pom.xml package

3. Levantar los servicios (postgres:15 en 127.0.0.1:5433 y flowable/flowable-ui:6.8.0 en 127.0.0.1:8080):
   docker compose up -d

4. Desplegar el modelo BPMN y la tabla DMN en el motor Flowable:
   ./motor-flowable/bpmn/deploy.sh

5. Levantar el backend FastAPI:
   backend/.venv/bin/uvicorn --app-dir backend app.main:app --reload --port 8000

## Ejecución de Módulos Auxiliares

- Consultas históricas (4.3.1, 4.3.2 y 4.3.3):
  backend/.venv/bin/python consultas-historicas/consultas.py
  (Opciones: all | resultados | preparacion | tareas | --json)

- Generador de instancias históricas de prueba:
  backend/.venv/bin/python consultas-historicas/generar_pruebas.py

- Simulador REST de comunicaciones de empresa (CLI interactiva, Sección 4.2.2):
  backend/.venv/bin/python simulador-rest/cli.py

- Aplicación Swing de preparación de materiales (app-materiales):
  mvn -f app-materiales/pom.xml exec:java

- Minería de procesos (mineria-procesos, Sección 4.4):
  python3 -m venv mineria-procesos/.venv
  mineria-procesos/.venv/bin/pip install -r mineria-procesos/requirements.txt
  mineria-procesos/.venv/bin/python mineria-procesos/exportar_logs_flowable.py
  mineria-procesos/.venv/bin/python mineria-procesos/analizar_procesos_pm4py.py

## Documentación

- Guía completa de inicialización y troubleshooting: docs/guia-inicializacion-proyecto.md
- Informe técnico de implementación: docs/informe_implementacion.md
