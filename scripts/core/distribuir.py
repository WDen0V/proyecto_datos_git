#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje
"""
distribuir.py  –  Copia registros desde la hoja BASE a las hojas OPERADOR_
y marca la columna N con "X" para no repetirlos.

Uso:
    python3 distribuir.py                         # 1 fila por operador
    python3 distribuir.py -c 30                   # 30 filas por operador
    python3 distribuir.py -o OPERADOR_JOAQUIN -c 10
"""

import os, sys, datetime, argparse, gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

# ------- CONFIGURACIÓN BÁSICA (cambia sólo si es necesario) -------
PILOTO_BASE_URL      = "https://docs.google.com/spreadsheets/d/11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ/edit"
OPERADORES_FOLDER_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"
COPIAS_DEFECTO       = 1           # filas por operador
# ------------------------------------------------------------------

# Ruta al JSON de credenciales (dentro de proyecto_datos/config/)
RUTA_CRED = os.path.join(os.path.dirname(__file__), "..", "config", "creds.json")

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

creds  = Credentials.from_service_account_file(RUTA_CRED, scopes=SCOPES)
gc     = gspread.authorize(creds)
drive  = build("drive", "v3", credentials=creds)

# ───────────────────── FUNCIONES AUXILIARES ─────────────────────

def obtener_operadores():
    """Devuelve lista de hojas que comiencen con OPERADOR_ y no tengan IGNORE."""
    q = (
        f"'{OPERADORES_FOLDER_ID}' in parents and "
        "mimeType='application/vnd.google-apps.spreadsheet' and trashed=false "
        "and name contains 'OPERADOR_'"
    )
    archivos = drive.files().list(q=q, fields="files(id,name)").execute()["files"]
    return sorted([f for f in archivos if "IGNORE" not in f["name"]], key=lambda f: f["name"])

def filas_disponibles(ws):
    """Filas cuyo valor en columna N está vacío."""
    datos = ws.get_all_values()[1:]          # salta el encabezado
    idx_n = 13                               # Columna N (0-based)
    return [(i + 2, fila) for i, fila in enumerate(datos) if len(fila) <= idx_n or fila[idx_n] == ""]

def marcar_con_x(wb, filas):
    """Marca la columna N con 'X' en las filas dadas."""
    wb.values_batch_update({
        "valueInputOption": "USER_ENTERED",
        "data": [{"range": f"BASE!N{n}", "values": [["X"]]} for n in filas]
    })

# ───────────────────── PROGRAMA PRINCIPAL ───────────────────

def main():
    # 0) Lee opciones
    parser = argparse.ArgumentParser(description="Reparte registros de BASE a hojas OPERADOR_")
    parser.add_argument("-o", "--operador", help="Nombre exacto de la hoja OPERADOR_", default=None)
    parser.add_argument("-c", "--copias", type=int, help="Filas por operador", default=COPIAS_DEFECTO)
    args = parser.parse_args()

    print("→ Operador:", args.operador or "TODOS")
    print("→ Filas por operador:", args.copias)

    # 1) Abre BASE y busca filas libres
    wb_base = gc.open_by_url(PILOTO_BASE_URL)
    ws_base = wb_base.worksheet("BASE")
    libres  = filas_disponibles(ws_base)
    if not libres:
        sys.exit("No hay filas disponibles para distribuir.")

    # 2) Lista de operadores
    ops = obtener_operadores()
    if args.operador:
        ops = [op for op in ops if op["name"] == args.operador]
        if not ops:
            sys.exit(f"No se encontró la hoja {args.operador}.")

    if not ops:
        sys.exit("No hay hojas OPERADOR_ disponibles.")

    # 3) Asigna filas
    asign = {op["id"]: [] for op in ops}
    puntero = 0
    for op in ops:
        cupo = min(args.copias, len(libres) - puntero)
        asign[op["id"]] = libres[puntero : puntero + cupo]
        puntero += cupo

    # 4) Copia a cada hoja de operador
    total = 0
    texto_log = []
    for op in ops:
        filas = asign[op["id"]]
        if not filas:
            continue

        hoja_op = gc.open_by_key(op["id"]).sheet1
        inicio  = len(hoja_op.get_all_values()) + 1
        valores = [[r[0], r[1], r[4], r[6]] for _, r in filas]  # A, B, E, G

        # Asegurar filas suficientes usando resize()
        ultima_fila = inicio + len(valores) - 1
        if ultima_fila > hoja_op.row_count:
            hoja_op.resize(rows=ultima_fila)

        hoja_op.update(values=valores, range_name=f"A{inicio}", value_input_option="USER_ENTERED")
        total += len(valores)
        texto_log.append(f"{op['name']}: se copiaron {len(valores)} filas (A{inicio}…A{ultima_fila})")

    # 5) Marca con X en BASE
    filas_marcadas = [n for sub in asign.values() for n, _ in sub]
    if filas_marcadas:
        marcar_con_x(wb_base, filas_marcadas)

    # 6) Guarda informe
    ruta_logs = os.path.join(os.path.dirname(__file__), "..", "logs")
    os.makedirs(ruta_logs, exist_ok=True)
    nombre = f"log_distribucion_{datetime.datetime.now():%Y%m%d_%H%M%S}.txt"
    with open(os.path.join(ruta_logs, nombre), "w", encoding="utf-8") as f:
        f.write("\n".join(texto_log))
    print(f"✔ Hecho. Copiadas {total} filas. Informe: logs/{nombre}")

if __name__ == "__main__":
    main()
