#!/usr/bin/env python3
import json
from pathlib import Path
import pandas as pd
import pm4py

BASE_DIR = Path(__file__).resolve().parent
DATOS_DIR = BASE_DIR / "datos"
XES_PATH = DATOS_DIR / "event_log_gestion_cursos.xes"
CSV_PATH = DATOS_DIR / "event_log_gestion_cursos.csv"
REPORTE_PATH = DATOS_DIR / "reporte_mineria_pm4py.json"


def analizar():
    if not XES_PATH.exists() or not CSV_PATH.exists():
        raise FileNotFoundError("Primero ejecuta exportar_logs_flowable.py para generar el CSV y XES.")

    log = pm4py.read_xes(str(XES_PATH))
    df = pd.read_csv(CSV_PATH)

    total_casos = int(df["case:concept:name"].nunique())
    total_eventos = int(len(df))

    # 1. Descubrimiento del grafo Directly-Follows (DFG)
    dfg, actividades_inicio, actividades_fin = pm4py.discover_dfg(log)

    # 2. Variantes de ejecucion mas frecuentes
    variantes = pm4py.get_variants_as_tuples(log)
    variantes_ordenadas = sorted(variantes.items(), key=lambda x: x[1], reverse=True)

    # 3. Tiempos promedio por actividad (cuellos de botella)
    tiempos_actividad = (
        df[df["duration_ms"] > 0]
        .groupby("concept:name")["duration_ms"]
        .agg(["count", "mean", "max"])
        .sort_values(by="mean", ascending=False)
    )

    # 4. Carga de trabajo por recurso (usuarios reales)
    carga_recursos = (
        df[df["org:resource"] != "sistema"]
        .groupby("org:resource")["concept:name"]
        .count()
        .sort_values(ascending=False)
    )

    print("=== RESUMEN DE MINERIA DE PROCESOS (PM4Py) ===")
    print(f"Casos analizados: {total_casos} | Eventos totales: {total_eventos}\n")

    print("--- Actividades de Inicio y Fin ---")
    print("Inicio:", dict(actividades_inicio))
    print("Fin:   ", dict(actividades_fin), "\n")

    print("--- Top Variantes de Ejecucion ---")
    for idx, (ruta, freq) in enumerate(variantes_ordenadas[:5], start=1):
        porcentaje = (freq / total_casos) * 100
        print(f"  {idx}. ({freq} casos - {porcentaje:.1f}%): {' -> '.join(ruta)}")

    print("\n--- Tiempos por Actividad (Deteccion de Cuellos de Botella) ---")
    for act, fila in tiempos_actividad.iterrows():
        print(
            f"  - {act:<32} | ejecuciones={int(fila['count']):<2} | "
            f"promedio={fila['mean']:.1f} ms | max={fila['max']:.1f} ms"
        )

    print("\n--- Participacion por Usuario (org:resource) ---")
    for usuario, cant in carga_recursos.items():
        print(f"  - {usuario:<15}: {int(cant)} tareas")

    reporte = {
        "total_casos": total_casos,
        "total_eventos": total_eventos,
        "actividades_inicio": dict(actividades_inicio),
        "actividades_fin": dict(actividades_fin),
        "variantes": [
            {"ruta": list(ruta), "casos": int(freq)} for ruta, freq in variantes_ordenadas
        ],
        "cuellos_de_botella": [
            {
                "actividad": act,
                "ejecuciones": int(fila["count"]),
                "promedio_ms": round(float(fila["mean"]), 2),
                "max_ms": round(float(fila["max"]), 2),
            }
            for act, fila in tiempos_actividad.iterrows()
        ],
        "carga_recursos": {str(k): int(v) for k, v in carga_recursos.items()},
    }

    REPORTE_PATH.write_text(json.dumps(reporte, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nReporte JSON guardado en: {REPORTE_PATH}")


if __name__ == "__main__":
    analizar()
