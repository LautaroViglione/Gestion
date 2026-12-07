# Gestión de Cursos

## Levantar el entorno local

1. Copiar el archivo de variables de entorno de ejemplo en la raíz del proyecto:
   ```bash
   cp .env.example .env
   ```

2. Levantar los servicios (`postgres:15` en `127.0.0.1:5433` y `flowable/flowable-ui:6.8.0` en `127.0.0.1:8080`):
   ```bash
   docker compose up -d
   ```

3. Validar la configuración de Compose (opcional):
   ```bash
   docker compose config
   ```

## Módulos, Consultas Históricas y Documentación

- **Informe técnico:** `docs/informe_implementacion.md`
- **Consultas históricas (`4.3.1`, `4.3.2` y `4.3.3`):** `backend/.venv/bin/python consultas-historicas/consultas.py` (admite `all`, `resultados`, `preparacion`, `tareas` y `--json`).
- **Otros módulos del repo:** `backend/`, `motor-flowable/`, `app-materiales/`, `simulador-rest/` y `mineria-procesos/`.
