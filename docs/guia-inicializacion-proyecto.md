	# Guía para inicializar el proyecto (Gestión de Cursos)

Esta guía sirve tanto para **quien recién clona el repositorio** como para **levantar el entorno después de reiniciar la PC**.

---
## Requisitos previos

* **Java 11** y **Maven 3** (necesarios para compilar las extensiones de Flowable):
* **Docker** y **Docker Compose** (`docker compose` o `docker-compose`).
* **Python 3** con módulo `venv`.
---

## 1. Primera vez:

1. **Clonar el repositorio y entrar a la carpeta:**
   ```bash
   git clone <URL_DEL_REPO>
   cd Gestion
   ```

2. **Crear el archivo de variables de entorno:**
   ```bash
   cp .env.example .env
   ```
   *(Si hace falta, editá `.env` con las credenciales de Postgres/Flowable que corresponda.)*

3. **Compilar las extensiones Java de Flowable (OBLIGATORIO antes de levantar Docker):**
   ```bash
   mvn -f motor-flowable/extensiones/pom.xml package
   ```
   Esto genera el archivo `motor-flowable/extensiones/target/flowable-extensiones-1.0.0.jar` que Docker monta dentro de Flowable.

4. **Levantar Postgres y Flowable UI:**
   ```bash
   sudo docker compose up -d
   ```
   *(Esperá ~30 segundos a que Flowable termine de iniciar.)*

5. **Inicializar la base de datos `institucion`:**
   ```bash
   sudo docker exec -i flowable-postgres psql -U flowable -f - < db/init.sql
   ```
   Para cargar datos de prueba en `db/datos_prueba.sql`:*
   ```bash
   sudo docker exec -i flowable-postgres psql -U flowable -d institucion -f - < db/datos_prueba.sql
   ```
   Para verificar que las tablas se crearon:
   ```bash
   sudo docker exec -i flowable-postgres psql -U flowable -d institucion -c "\dt"
   ```

6. **Instalar dependencias y levantar el backend FastAPI:**
   ```bash
   cd backend
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   .venv/bin/uvicorn app.main:app --reload --port 8000
   ```
   También se puede activar el entorno con
   ```bash
    `source .venv/bin/activate` y luego correr `uvicorn app.main:app --reload --port 8000`.)
	```
---
## 2. Tras reiniciar:  

1. **Levantar Postgres y Flowable (desde `Gestion/`):**
   ```bash
   sudo docker compose up -d
   ```
   *(Solo volver a correr `mvn -f motor-flowable/extensiones/pom.xml package` si se modificó código Java en `motor-flowable/extensiones/`.)*

2. **Levantar el backend FastAPI en otra terminal, desde `Gestion/`:**
   ```bash
   cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
   ```

3. **Apagar los contenedores al terminar:**
   ```bash
   sudo docker compose down
   ```

---

## 3. Cómo ver el diagrama en Flowable

1. Entrar a **Flowable Modeler**: `http://localhost:8080/flowable-ui/modeler/`
2. Abrir **App**, verificá que tenga tu proceso BPMN incluido y apretá **Publish**.
3. Entrar a **Flowable Workflow**: `http://localhost:8080/flowable-ui/workflow/`
4. Entrar a tu App → **Processes** → **Start process** para iniciar una instancia.
5. Ir a la pestaña **Processes** (arriba) → hacer clic en la instancia iniciada → **Show diagram**.

---

## 4. Problemas comunes y cómo arreglarlos

### Error de Docker: `not a directory: Are you trying to mount a directory onto a file`
**Por qué pasa:** Se corrió `docker compose up -d` antes de compilar el `.jar` con Maven. Docker creó una carpeta vacía llamada `flowable-extensiones-1.0.0.jar` en lugar de un archivo.

**Solución:**
```bash
sudo rm -rf motor-flowable/extensiones/target/flowable-extensiones-1.0.0.jar
mvn -f motor-flowable/extensiones/pom.xml package
sudo docker compose up -d
```

---

### Troubleshootear problemas de Flowable

```bash
sudo docker logs -f --tail 50 flowable-persistente
```

---

### Puerto 8080 o 5433 ya está en uso
**Por qué pasa:** Quedó otro contenedor o servicio local usando el puerto.

**Solución:**
```bash
sudo docker ps
```
Si hay contenedores viejos corriendo, bajarlos con `sudo docker compose down`.


---

## 5. Ejecutar los módulos auxiliares (CLI REST, App Swing y Minería)

Desde la raíz Gestion/ (con Docker y Flowable levantados):

1. Simulador REST de comunicaciones de la empresa (CLI interactiva):
   backend/.venv/bin/python simulador-rest/cli.py

2. Aplicación de escritorio Java Swing (app-materiales):
   mvn -f app-materiales/pom.xml exec:java

3. Consultas históricas (4.3.1, 4.3.2 y 4.3.3):
   backend/.venv/bin/python consultas-historicas/consultas.py --json

4. Minería de procesos (exportación CSV/XES y análisis con PM4Py):
   python3 -m venv mineria-procesos/.venv
   mineria-procesos/.venv/bin/pip install -r mineria-procesos/requirements.txt
   mineria-procesos/.venv/bin/python mineria-procesos/exportar_logs_flowable.py
   mineria-procesos/.venv/bin/python mineria-procesos/analizar_procesos_pm4py.py
