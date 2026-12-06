#!/usr/bin/env bash
set -euo pipefail

# Cargar variables de .env si existe en la raíz del proyecto
if [ -f ".env" ]; then
  set -a
  source .env
  set +a
fi

FLOWABLE_URL="${FLOWABLE_REST_URL:-http://localhost:8080/flowable-ui/process-api}"
ADMIN_USER="${FLOWABLE_REST_USUARIO:-admin}"
ADMIN_PASS="${FLOWABLE_REST_CLAVE:-test}"
USER_PASS="${CLAVE_USUARIOS:-1234}"

post() {
  curl -s -o /tmp/flowable_idm.json -w "%{http_code}" \
    -u "$ADMIN_USER:$ADMIN_PASS" \
    -H "Content-Type: application/json" \
    -X POST "$FLOWABLE_URL$1" -d "$2"
}

check() {
  case "$1" in
    200|201) echo "  OK: $2" ;;
    409)     echo "  YA EXISTIA: $2" ;;
    *)       echo "  ERROR ($1) en $2: $(cat /tmp/flowable_idm.json)"; exit 1 ;;
  esac
}

echo "Creando grupos en $FLOWABLE_URL..."
check "$(post /identity/groups '{"id":"administracion","name":"Administracion","type":"assignment"}')" "grupo administracion"
check "$(post /identity/groups '{"id":"docentes","name":"Docentes","type":"assignment"}')" "grupo docentes"

echo "Creando usuarios y asignando grupos..."
USUARIOS=(
  "jefe_admin|Marcos|JefeAdmin|jefe_admin@institucion.edu.ar|administracion"
  "admin_2|Hector|Admin|admin_2@institucion.edu.ar|administracion"
  "jefe_docente|Maria|JefeDocente|jefe_docente@institucion.edu.ar|docentes"
  "docente_2|Gaston|Docente|docente_2@institucion.edu.ar|docentes"
  "docente_3|Juan|Docente|docente_3@institucion.edu.ar|docentes"
)

for item in "${USUARIOS[@]}"; do
  IFS='|' read -r id nombre apellido email grupo <<< "$item"
  check "$(post /identity/users "{\"id\":\"$id\",\"firstName\":\"$nombre\",\"lastName\":\"$apellido\",\"email\":\"$email\",\"password\":\"$USER_PASS\"}")" "usuario $id"
  check "$(post "/identity/groups/$grupo/members" "{\"userId\":\"$id\"}")" "$id -> $grupo"
done

echo "Listo."
