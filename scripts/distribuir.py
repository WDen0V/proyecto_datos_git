#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje

"""
distribuir.py – Versión interactiva con `questionary`
──────────────────────────────────────────────────────
Distribuye filas desde BASE a hojas OPERADOR_ a través de un menú de consola.

Instalar requerimientos:
    pip install questionary
"""

import os, sys, datetime, gspread, questionary
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

# ── CONFIGURACIÓN ──────────────────────────────────────────────
PILOTO_BASE_URL      = "https://docs.google.com/spreadsheets/d/11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ/edit"
OPERADORES_FOLDER_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"
RUTA_CRED = os.path.join(os.path.dirname(__file__), "..", "config", "creds.json")
SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
# ───────────────────────────────────────────────────────────────

creds  = Credentials.from_service_account_file(RUTA_CRED, scopes=SCOPES)
gc     = gspread.authorize(creds)
drive  = build("drive", "v3", credentials=creds)

def obtener_operadores():
    q = (
        f"'{OPERADORES_FOLDER_ID}' in parents and "
        "mimeType='application/vnd.google-apps.spreadsheet' and trashed=false "
        "and name contains 'OPERADOR_'"
    )
    archivos = drive.files().list(q=q, fields="files(id,name)").execute()["files"]
    return sorted([f for f in archivos if "IGNORE" not in f["name"]], key=lambda f: f["name"])

def filas_disponibles(ws):
    datos = ws.get_all_values()[1:]
    idx_n = 13
    return [(i + 2, fila) for i, fila in enumerate(datos) if len(fila) <= idx_n or fila[idx_n] == ""]

def marcar_con_x(wb, filas):
    wb.values_batch_update({
        "valueInputOption": "USER_ENTERED",
        "data": [{"range": f"BASE!N{n}", "values": [["X"]]} for n in filas]
    })

def main():
    print("⏳ Cargando operadores disponibles...")
    operadores = obtener_operadores()
    if not operadores:
        sys.exit("No se encontraron hojas de operadores.")

    # Paso 1 – Elegir operadores
    seleccion = questionary.checkbox(
        "¿A qué operadores querés distribuir registros?",
        choices=[op["name"] for op in operadores]
    ).ask()

    if not seleccion:
        sys.exit("No seleccionaste ningún operador.")

    # Paso 2 – Cantidad por operador
    cantidades = {}
    for nombre in seleccion:
        cantidad = questionary.text(
            f"¿Cuántas filas querés asignar a {nombre}?",
            validate=lambda val: val.isdigit() and int(val) > 0
        ).ask()
        cantidades[nombre] = int(cantidad)

    # Paso 3 – Abrir hoja BASE y verificar filas
    wb_base = gc.open_by_url(PILOTO_BASE_URL)
    ws_base = wb_base.worksheet("BASE")
    libres = filas_disponibles(ws_base)
    if not libres:
        sys.exit("No hay filas disponibles para distribuir.")

    # Paso 4 – Preparar asignaciones
    asign = {}
    puntero = 0
    texto_log = []
    total = 0

    for nombre in seleccion:
        operador = next(op for op in operadores if op["name"] == nombre)
        cupo = cantidades[nombre]
        disponibles = libres[puntero : puntero + cupo]
        if not disponibles:
            print(f"→ {nombre}: sin asignación (no hay más filas disponibles)")
            texto_log.append(f"{nombre}: sin asignación")
            continue

        hoja_op = gc.open_by_key(operador["id"]).sheet1
        inicio  = len(hoja_op.get_all_values()) + 1
        valores = [[r[0], r[1], r[4], r[6]] for _, r in disponibles]
        ultima_fila = inicio + len(valores) - 1

        if ultima_fila > hoja_op.row_count:
            hoja_op.resize(rows=ultima_fila)

        hoja_op.update(values=valores, range_name=f"A{inicio}", value_input_option="USER_ENTERED")
        print(f"→ {nombre}: se copiaron {len(valores)} filas (A{inicio}…A{ultima_fila})")
        texto_log.append(f"{nombre}: se copiaron {len(valores)} filas (A{inicio}…A{ultima_fila})")
        total += len(valores)
        asign[nombre] = [n for n, _ in disponibles]
        puntero += len(valores)

    # Paso 5 – Marcar con X
    filas_marcadas = [n for sub in asign.values() for n in sub]
    if filas_marcadas:
        marcar_con_x(wb_base, filas_marcadas)

    # Paso 6 – Guardar log
    ruta_logs = os.path.join(os.path.dirname(__file__), "..", "logs")
    os.makedirs(ruta_logs, exist_ok=True)
    nombre = f"log_distribucion_{datetime.datetime.now():%Y%m%d_%H%M%S}.txt"
    with open(os.path.join(ruta_logs, nombre), "w", encoding="utf-8") as f:
        f.write("\n".join(texto_log))
    print(f"\n✔ Hecho. Total distribuidos: {total} registros.")
    print(f"📝 Log: logs/{nombre}")

if __name__ == "__main__":
    main()

