#!/usr/bin/env bash
# Levanta todo el entorno (primera vez o despues de reiniciar la PC).
# Uso: demo/0_iniciar_todo.sh [--demo] [--redeploy]
#   --demo      ademas carga los datos de demo (demo/seed_demo.py base)
#   --redeploy  vuelve a desplegar el BPMN y el DMN aunque ya existan
cd "$(dirname "$0")/.." || exit 1

CON_DEMO=0
REDEPLOY=0
for a in "$@"; do
  case "$a" in
    --demo) CON_DEMO=1 ;;
    --redeploy) REDEPLOY=1 ;;
  esac
done

fallo() {
  echo
  echo "ERROR: $1"
  read -r -p "Enter para cerrar..."
  exit 1
}

paso() { echo; echo "== $1"; }

for cmd in docker mvn python3 curl; do
  command -v "$cmd" >/dev/null 2>&1 || fallo "Falta '$cmd' (ver requisitos en la guia de inicializacion)."
done

# 1. Variables de entorno
paso "Variables de entorno"
if [ ! -f .env ]; then
  cp .env.example .env && echo "Creado .env a partir de .env.example"
fi
set -a
# shellcheck disable=SC1091
source .env
set +a
FLOWABLE_API="${FLOWABLE_REST_URL:-http://localhost:8080/flowable-ui/process-api}"
FLOWABLE_USER="${FLOWABLE_REST_USUARIO:-admin}"
FLOWABLE_PASS="${FLOWABLE_REST_CLAVE:-test}"
PG_USER="${POSTGRES_USER:-flowable}"

# Docker con o sin sudo, segun el permiso del usuario
SUDO=""
docker info >/dev/null 2>&1 || SUDO="sudo"
DOCKER="$SUDO docker"
if $DOCKER compose version >/dev/null 2>&1; then
  COMPOSE="$DOCKER compose"
else
  COMPOSE="$SUDO docker-compose"
fi

# 2. Extensiones Java (compila solo si falta el .jar o hay .java mas nuevos)
paso "Extensiones Java"
JAR="motor-flowable/extensiones/target/flowable-extensiones-1.0.0.jar"
REBUILD=0
if [ -d "$JAR" ]; then
  echo "El .jar es una carpeta (Docker se adelanto a Maven); la borro."
  $SUDO rm -rf "$JAR"
fi
if [ ! -f "$JAR" ] || [ -n "$(find motor-flowable/extensiones/src -name '*.java' -newer "$JAR" -print -quit)" ]; then
  echo "Compilando..."
  mvn -q -f motor-flowable/extensiones/pom.xml package || fallo "Fallo la compilacion con Maven."
  REBUILD=1
else
  echo "El .jar esta al dia."
fi

# 3. Postgres y Flowable
paso "Docker (Postgres + Flowable)"
$COMPOSE up -d || fallo "docker compose up fallo."
if [ "$REBUILD" = 1 ]; then
  echo "Se recompilaron las extensiones: reinicio Flowable."
  $COMPOSE restart flowable || fallo "No pude reiniciar Flowable."
fi

echo -n "Esperando a Postgres"
for _ in $(seq 1 30); do
  $DOCKER exec flowable-postgres pg_isready -U "$PG_USER" >/dev/null 2>&1 && break
  echo -n "."
  sleep 2
done
echo
$DOCKER exec flowable-postgres pg_isready -U "$PG_USER" >/dev/null 2>&1 || fallo "Postgres no responde."

# 4. Base institucion (db/init.sql es idempotente)
paso "Base de datos institucion"
$DOCKER exec -i flowable-postgres psql -q -U "$PG_USER" -f - < db/init.sql >/dev/null \
  || fallo "No pude inicializar db/init.sql."
echo "OK"

# 5. Esperar a Flowable
paso "Flowable"
echo -n "Esperando a que arranque (puede tardar un par de minutos)"
code=""
for _ in $(seq 1 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -u "$FLOWABLE_USER:$FLOWABLE_PASS" \
    "$FLOWABLE_API/repository/process-definitions?size=1")
  [ "$code" = "200" ] && break
  echo -n "."
  sleep 3
done
echo
[ "$code" = "200" ] || fallo "Flowable no respondio. Mira los logs: $DOCKER logs --tail 50 flowable-persistente"
echo "OK"

# 6. Usuarios y grupos del personal (solo si faltan)
paso "Usuarios del personal (IDM)"
code=$(curl -s -o /dev/null -w '%{http_code}' -u "$FLOWABLE_USER:$FLOWABLE_PASS" "$FLOWABLE_API/identity/users/jefe_admin")
if [ "$code" = "200" ]; then
  echo "Ya existen."
else
  bash motor-flowable/idm/crear_usuarios.sh || echo "AVISO: crear_usuarios.sh reporto un problema (revisa la salida de arriba)."
fi

# 7. Despliegue del BPMN y el DMN (solo si no estan, o con --redeploy)
paso "Proceso modelo_gestion"
total=$(curl -s -u "$FLOWABLE_USER:$FLOWABLE_PASS" \
  "$FLOWABLE_API/repository/process-definitions?key=modelo_gestion&latest=true" | grep -o '"total":[0-9]*' | grep -o '[0-9]*')
if [ "${total:-0}" = "0" ] || [ "$REDEPLOY" = 1 ]; then
  bash motor-flowable/bpmn/deploy.sh || fallo "Fallo el despliegue del BPMN/DMN."
else
  echo "Ya esta desplegado (usa --redeploy para forzarlo)."
fi

# 8. Backend: venv y dependencias
paso "Backend"
if [ ! -x backend/.venv/bin/python ]; then
  echo "Creando backend/.venv e instalando dependencias..."
  python3 -m venv backend/.venv || fallo "No pude crear el venv."
  backend/.venv/bin/pip install -q -r backend/requirements.txt || fallo "Fallo pip install."
fi

# 9. Datos de demo (opcional)
if [ "$CON_DEMO" = 1 ]; then
  paso "Datos de demo"
  backend/.venv/bin/python demo/seed_demo.py base || echo "AVISO: la carga de demo no se completo (ver mensaje de arriba)."
fi

# 10. Levantar el backend (en esta misma terminal; Ctrl+C lo detiene)
if curl -s -o /dev/null http://localhost:8000/health; then
  echo
  echo "El backend ya esta corriendo en el puerto 8000."
  read -r -p "Enter para cerrar..."
  exit 0
fi

paso "Todo listo"
echo "Sitio:         http://localhost:8000"
echo "Flowable UI:   http://localhost:8080/flowable-ui/"
echo "Para detener el backend: Ctrl+C. Para apagar Docker: demo/5_apagar_todo.sh"
echo
backend/.venv/bin/uvicorn --app-dir backend app.main:app --reload --port 8000
read -r -p "Enter para cerrar..."
