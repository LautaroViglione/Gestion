#!/usr/bin/env python3
import os
from pathlib import Path
import pandas as pd
import requests

FLOWABLE_REST_URL = os.getenv(
    "FLOWABLE_REST_URL", "http://localhost:8080/flowable-ui/process-api"
)
FLOWABLE_USER = os.getenv("FLOWABLE_REST_USUARIO", "admin")
FLOWABLE_PASS = os.getenv("FLOWABLE_REST_CLAVE", "test")
PROCESS_KEY = os.getenv("PROCESS_DEFINITION_KEY", "modelo_gestion")

OUTPUT_DIR = Path(__file__).resolve().parent / "datos"
CSV_PATH = OUTPUT_DIR / "event_log_gestion_cursos.csv"
XES_PATH = OUTPUT_DIR / "event_log_gestion_cursos.xes"


def obtener_actividades_historicas() -> list[dict]:
    url = f"{FLOWABLE_REST_URL}/history/historic-activity-instances"
    params = {
        "processDefinitionKey": PROCESS_KEY,
        "size": 1000,
        "sort": "startTime",
        "order": "asc",
    }
    resp = requests.get(url, params=params, auth=(FLOWABLE_USER, FLOWABLE_PASS), timeout=15)
    resp.raise_for_status()
    return resp.json().get("data", [])


def construir_dataframe(actividades: list[dict]) -> pd.DataFrame:
    filas = []
    for act in actividades:
        tipo = act.get("activityType")
        # Excluimos sequenceFlow para que las transiciones no aparezcan como nodos duplicados
        if tipo == "sequenceFlow":
            continue

        activity_id = act.get("activityId") or "actividad_sin_id"
        activity_name = act.get("activityName") or activity_id
        assignee = act.get("assignee") or "sistema"
        start_time = act.get("startTime")
        end_time = act.get("endTime")

        if not start_time:
            continue

        filas.append(
            {
                "case:concept:name": str(act.get("processInstanceId")),
                "concept:name": activity_id,
                "activity_label": activity_name,
                "activity_type": tipo,
                "org:resource": assignee,
                "time:timestamp": start_time,
                "end_timestamp": end_time or start_time,
                "duration_ms": act.get("durationInMillis") or 0,
            }
        )

    df = pd.DataFrame(filas)
    if df.empty:
        return df

    df["time:timestamp"] = pd.to_datetime(df["time:timestamp"], utc=True)
    df["end_timestamp"] = pd.to_datetime(df["end_timestamp"], utc=True)
    df = df.sort_values(by=["case:concept:name", "time:timestamp"]).reset_index(drop=True)
    return df


def exportar():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Consultando historial de '{PROCESS_KEY}' en {FLOWABLE_REST_URL}...")
    actividades = obtener_actividades_historicas()
    df = construir_dataframe(actividades)

    if df.empty:
        print("No se encontraron eventos históricos para exportar. Ejecutá alguna instancia primero.")
        return

    df.to_csv(CSV_PATH, index=False)
    print(f"CSV generado ({len(df)} eventos, {df['case:concept:name'].nunique()} casos): {CSV_PATH}")

    try:
        import pm4py

        log_formateado = pm4py.format_dataframe(
            df,
            case_id="case:concept:name",
            activity_key="concept:name",
            timestamp_key="time:timestamp",
        )
        pm4py.write_xes(log_formateado, str(XES_PATH))
        print(f"XES generado para PM4Py: {XES_PATH}")
    except ImportError:
        print("Aviso: pm4py no está instalado en este entorno; se generó solo el CSV.")


if __name__ == "__main__":
    exportar()
