#!/usr/bin/env bash
set -euo pipefail

if [ -f ".env" ]; then
  set -a
  source .env
  set +a
fi

BASE_URL="${FLOWABLE_BASE_URL:-http://localhost:8080/flowable-ui}"
PROCESS_API="${FLOWABLE_REST_URL:-$BASE_URL/process-api}"
DMN_API="$BASE_URL/dmn-api"
ADMIN_USER="${FLOWABLE_REST_USUARIO:-admin}"
ADMIN_PASS="${FLOWABLE_REST_CLAVE:-test}"

DMN_FILE="motor-flowable/dmn/viabilidad_curso.dmn"
BPMN_FILE="motor-flowable/bpmn/gestion_cursos.bpmn20.xml"

echo "1. Desplegando DMN ($DMN_FILE)..."
CODE_DMN=$(curl -s -o /tmp/flowable_deploy_dmn.json -w "%{http_code}" \
  -u "$ADMIN_USER:$ADMIN_PASS" \
  -F "file=@$DMN_FILE" \
  "$DMN_API/dmn-repository/deployments")

if [ "$CODE_DMN" = "201" ]; then
  echo "   OK DMN (HTTP 201)"
else
  echo "   ERROR DMN (HTTP $CODE_DMN):"
  cat /tmp/flowable_deploy_dmn.json
  exit 1
fi

echo "2. Desplegando BPMN ($BPMN_FILE)..."
CODE_BPMN=$(curl -s -o /tmp/flowable_deploy_bpmn.json -w "%{http_code}" \
  -u "$ADMIN_USER:$ADMIN_PASS" \
  -F "file=@$BPMN_FILE" \
  "$PROCESS_API/repository/deployments")

if [ "$CODE_BPMN" = "201" ]; then
  echo "   OK BPMN (HTTP 201)"
else
  echo "   ERROR BPMN (HTTP $CODE_BPMN):"
  cat /tmp/flowable_deploy_bpmn.json
  exit 1
fi
