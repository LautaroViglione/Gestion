#!/usr/bin/env python3
import os
import random
import time
import requests

API = os.getenv("FLOWABLE_REST_URL", "http://localhost:8080/flowable-ui/process-api")
ADMIN_AUTH = (os.getenv("FLOWABLE_REST_USUARIO", "admin"), os.getenv("FLOWABLE_REST_CLAVE", "test"))

USUARIOS_ADMIN = ["jefe_admin", "admin_2"]
USUARIOS_DOCENTES = ["jefe_docente", "docente_2", "docente_3"]


def iniciar_instancia(cupo: int, horas: int, propuesta_id: int) -> str:
    resp = requests.post(
        f"{API}/runtime/process-instances",
        auth=ADMIN_AUTH,
        json={
            "processDefinitionKey": "gestion_cursos",
            "variables": [
                {"name": "cupo_estimado", "value": cupo},
                {"name": "duracion_horas", "value": horas},
                {"name": "propuesta_id", "value": propuesta_id},
                {"name": "empresa_id", "value": random.randint(1, 5)},
            ],
        },
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()["id"]


def reclamar_y_completar(inst_id: str, grupo: str, usuario: str, demora_seg: float, variables: list | None = None):
    resp = requests.get(
        f"{API}/runtime/tasks",
        auth=ADMIN_AUTH,
        params={"processInstanceId": inst_id, "candidateGroup": grupo},
        timeout=10,
    )
    resp.raise_for_status()
    tareas = resp.json().get("data", [])
    if not tareas:
        return

    task_id = tareas[0]["id"]

    requests.post(
        f"{API}/runtime/tasks/{task_id}",
        auth=ADMIN_AUTH,
        json={"action": "claim", "assignee": usuario},
        timeout=10,
    ).raise_for_status()

    time.sleep(demora_seg)

    payload = {"action": "complete"}
    if variables:
        payload["variables"] = variables

    requests.post(
        f"{API}/runtime/tasks/{task_id}",
        auth=ADMIN_AUTH,
        json=payload,
        timeout=10,
    ).raise_for_status()


def cancelar_en_preparacion(inst_id: str):
    resp = requests.get(
        f"{API}/runtime/executions",
        auth=ADMIN_AUTH,
        params={"processInstanceId": inst_id, "messageEventSubscriptionName": "cancelar_curso"},
        timeout=10,
    )
    resp.raise_for_status()
    ejecuciones = resp.json().get("data", [])
    if not ejecuciones:
        return

    exec_id = ejecuciones[0]["id"]
    requests.post(
        f"{API}/runtime/executions/{exec_id}",
        auth=ADMIN_AUTH,
        json={"action": "messageEventReceived", "messageName": "cancelar_curso"},
        timeout=10,
    ).raise_for_status()


def simular():
    random.seed(42)
    escenarios = (
        ["rechazo_dmn"] * 5
        + ["rechazo_acuerdo"] * 4
        + ["cancelado_preparacion"] * 4
        + ["camino_feliz"] * 12
    )
    random.shuffle(escenarios)

    print(f"Ejecutando {len(escenarios)} casos simulados en Flowable...")

    for idx, escenario in enumerate(escenarios, start=1):
        if escenario == "rechazo_dmn":
            inst_id = iniciar_instancia(cupo=random.randint(3, 9), horas=random.randint(4, 12), propuesta_id=100 + idx)
            print(f"[{idx:02d}] {escenario} -> instancia {inst_id}")
            continue

        inst_id = iniciar_instancia(cupo=random.randint(15, 40), horas=random.randint(12, 40), propuesta_id=100 + idx)

        # 1. Redactar acuerdo (administracion)
        reclamar_y_completar(
            inst_id,
            grupo="administracion",
            usuario=random.choice(USUARIOS_ADMIN),
            demora_seg=random.uniform(0.15, 0.45),
        )

        # 2. Firmar acuerdo (docentes) - mayor demora para simular cuello de botella
        if escenario == "rechazo_acuerdo":
            reclamar_y_completar(
                inst_id,
                grupo="docentes",
                usuario=random.choice(USUARIOS_DOCENTES),
                demora_seg=random.uniform(0.30, 0.70),
                variables=[{"name": "acuerdo_aprobado", "value": False}],
            )
            print(f"[{idx:02d}] {escenario} -> instancia {inst_id}")
            continue

        reclamar_y_completar(
            inst_id,
            grupo="docentes",
            usuario=random.choice(USUARIOS_DOCENTES),
            demora_seg=random.uniform(0.50, 1.10),
            variables=[{"name": "acuerdo_aprobado", "value": True}],
        )

        # 3. Etapa de preparacion paralela
        if escenario == "cancelado_preparacion":
            docente = random.choice(USUARIOS_DOCENTES)
            reclamar_y_completar(
                inst_id,
                grupo="docentes",
                usuario=docente,
                demora_seg=random.uniform(0.20, 0.50),
            )
            cancelar_en_preparacion(inst_id)
            reclamar_y_completar(
                inst_id,
                grupo="docentes",
                usuario=docente,
                demora_seg=random.uniform(0.10, 0.30),
            )
            print(f"[{idx:02d}] {escenario} -> instancia {inst_id}")
            continue

        # Camino feliz: completan ambas ramas en distinto orden
        orden = ["docentes", "admin"] if random.random() < 0.5 else ["admin", "docentes"]
        for rama in orden:
            if rama == "docentes":
                reclamar_y_completar(
                    inst_id,
                    grupo="docentes",
                    usuario=random.choice(USUARIOS_DOCENTES),
                    demora_seg=random.uniform(0.30, 0.80),
                )
            else:
                reclamar_y_completar(
                    inst_id,
                    grupo="administracion",
                    usuario=random.choice(USUARIOS_ADMIN),
                    demora_seg=random.uniform(0.20, 0.60),
                )

        print(f"[{idx:02d}] {escenario} -> instancia {inst_id}")

    print("Simulacion finalizada.")


if __name__ == "__main__":
    simular()
