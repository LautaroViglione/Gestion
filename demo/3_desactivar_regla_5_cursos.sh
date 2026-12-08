#!/usr/bin/env bash
cd "$(dirname "$0")/.." || exit 1
PY="backend/.venv/bin/python"
if [ ! -x "$PY" ]; then echo "No encuentro backend/.venv. Ver README (instalar el venv del backend)."; read -r -p "Enter para cerrar..."; exit 1; fi
"$PY" demo/seed_demo.py viabilidad-off
read -r -p "Enter para cerrar..."
