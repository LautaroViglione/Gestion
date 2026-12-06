#!/usr/bin/env bash
set -euo pipefail

if [ -f ".env" ]; then
  set -a
  source .env
  set +a
fi

FLOWABLE_URL="${FLOWABLE_REST_URL:-http://localhost:8080/flowable-ui/process-api}"
ADMIN_USER="${FLOWABLE_REST_USUARIO:-admin}"
ADMIN_PASS="${FLOWABLE_REST_CLAVE:-test}"
BPMN_FILE="motor-flowable/bpmn/gestion_cursos.bpmn20.xml"

echo "Desplegando $BPMN_FILE en $FLOWABLE_URL..."
HTTP_CODE=$(curl -s -o /tmp/flowable_deploy.json -w "%{http_code}" \
  -u "$ADMIN_USER:$ADMIN_PASS" \
  -F "file=@$BPMN_FILE" \
  "$FLOWABLE_URL/repository/deployments")

if [ "$HTTP_CODE" = "201" ]; then
  echo "OK (HTTP 201): Despliegue exitoso."
  cat /tmp/flowable_deploy.json
  echo ""
else
  echo "ERROR (HTTP $HTTP_CODE):"
  cat /tmp/flowable_deploy.json
  exit 1
fi
