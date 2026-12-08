#!/usr/bin/env bash
# Apaga Postgres y Flowable (los datos se conservan en el volumen de Docker).
cd "$(dirname "$0")/.." || exit 1
SUDO=""
docker info >/dev/null 2>&1 || SUDO="sudo"
if $SUDO docker compose version >/dev/null 2>&1; then
  $SUDO docker compose down
else
  $SUDO docker-compose down
fi
echo "Recorda cerrar la terminal del backend (Ctrl+C) si sigue abierta."
read -r -p "Enter para cerrar..."
