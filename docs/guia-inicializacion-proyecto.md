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


## 6. Resetear el entorno desde cero

Sirve para dejar Flowable y la base `institucion` como recién instalados (por ejemplo, si quedaron apps, modelos o despliegues viejos del Modeler). Solo afecta a **tu** entorno local: cada integrante tiene su propio Docker y su propio volumen.

### Qué se pierde
* Todo lo de Flowable: apps y modelos del Modeler, despliegues, instancias, historia, usuarios y grupos.
* Todo lo de la base `institucion`: empresas, cursos, propuestas y credenciales de empresa.

El repositorio no se toca (BPMN, DMN, código, `.env`, el `.jar` de las extensiones y el venv del backend). Si tenés un modelo que existe **solo** en el Modeler y no en el repo, descargá su XML antes de resetear.

### Procedimiento (desde `Gestion/`)

1. Detener el backend (Ctrl+C en su terminal) y borrar contenedores **y volumen de datos**:
   ```bash
   sudo docker compose down -v
   ```
   El `-v` es lo que borra la base. Sin él, los datos se conservan.

2. Volver a levantar todo, con **una** de estas dos opciones:

   **a) Con el script (recomendado):**
   ```bash
   demo/0_iniciar_todo.sh
   ```
   Levanta Docker, inicializa `institucion`, crea los usuarios del personal, despliega el BPMN y el DMN del repo y arranca el backend. Con `--demo` carga además los datos de demostración.

   **b) A mano:**
   ```bash
   sudo docker compose up -d
   sudo docker exec -i flowable-postgres psql -U flowable -f - < db/init.sql
   bash motor-flowable/idm/crear_usuarios.sh
   bash motor-flowable/bpmn/deploy.sh
   cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
   ```
   (Esperá ~30 segundos tras el `up -d` a que Flowable termine de arrancar antes de correr `crear_usuarios.sh` y `deploy.sh`. El primer arranque tarda más porque Flowable crea sus tablas.)

3. (Opcional) Cargar los datos de demostración: `demo/1_cargar_datos.sh`.

### El proceso se despliega por REST, no desde el Modeler
No hace falta crear una app ni publicar nada en el Modeler: `deploy.sh` sube el BPMN y el DMN del repo directo al motor. Mantené esa única vía. Si publicás desde el Modeler **y** desplegás por REST, la versión más reciente pisa a la otra y terminan conviviendo dos modelos distintos.

Si modificás `motor-flowable/bpmn/modelo.bpmn20.xml` o el DMN, volvé a desplegar con:
```bash
bash motor-flowable/bpmn/deploy.sh      # o: demo/0_iniciar_todo.sh --redeploy
```
Las instancias ya creadas siguen con la versión con la que nacieron; las nuevas usan la última.