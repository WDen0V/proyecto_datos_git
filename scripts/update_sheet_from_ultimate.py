#!/usr/bin/env python3
"""
Toma cada *_ultimate.xlsx* de las carpetas OPERADOR_*, busca coincidencias
por columna B en el Google Sheet 'Base Principal' y, si la columna J está
vacía, rellena varias columnas según un mapeo definido.

Autor: ChatGPT · 2025-07-02
"""

import re
from pathlib import Path
import pandas as pd
import gspread
from gspread.utils import rowcol_to_a1
from google.oauth2.service_account import Credentials

# ---------- CONFIGURACIÓN ----------
BASE_DIR = Path("/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM")
CREDS_PATH = Path("config/creds.json")
SPREAD_ID  = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
SHEET_NAME = 0                       # 0 = primera pestaña
# -----------------------------------

# Columns (0-based) en DataFrame
EXCEL_COLS = {"E": 4, "F": 5, "G": 6, "H": 7, "I": 8, "B": 1}

# Column indices (0-based) en el Google Sheet
SHEET_COLS = {
    "B": 1, "J": 9, "K": 10, "L": 11, "M": 12, "O": 14, "S": 18
}

def load_sheet():
    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = Credentials.from_service_account_file(CREDS_PATH, scopes=scopes)
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(SPREAD_ID)
    ws = sh.get_worksheet(SHEET_NAME)   # por índice
    data = ws.get_all_values()
    return ws, data                      # ws: Worksheet, data: list[list[str]]

def build_index(data):
    """Devuelve dict {valor_B: fila_idx_1-based}"""
    idx = {}
    for i, row in enumerate(data, start=1):  # Google Sheets usa 1-based
        if len(row) > SHEET_COLS["B"]:
            key = row[SHEET_COLS["B"]].strip()
            if key:                          # evita claves vacías
                idx.setdefault(key, i)       # conserva primera aparición
    return idx

def queue_update(reqs, row, col, value):
    """Añade una celda a la lista de batch requests."""
    a1 = rowcol_to_a1(row, col + 1)          # col +1 → A1 usa 1-based
    reqs.append({"range": a1, "values": [[value]]})

def process_excel(path, sheet_idx, ws, sheet_data, row_index):
    df = pd.read_excel(path, sheet_name=sheet_idx, dtype=str, engine="openpyxl")
    df.fillna("", inplace=True)

    operator = re.search(r"OPERADOR_(.+?)_ultimate", path.name, re.I)
    operador_name = operator.group(1) if operator else "UNKNOWN"

    batch = []                                # batch_update request list
    updates = 0

    for _, r in df.iterrows():
        key = r.iloc[EXCEL_COLS["B"]].strip()
        if not key:
            continue
        sheet_row = row_index.get(key)
        if not sheet_row:
            continue

        valor_j = sheet_data[sheet_row - 1][SHEET_COLS["J"]].strip() \
                  if len(sheet_data[sheet_row - 1]) > SHEET_COLS["J"] else ""
        if valor_j:                           # ya tiene datos → no tocar
            continue

        # ---------- Mapear columnas ----------
        mapping = [
            ("E", "J"), ("F", "L"), ("G", "S"),
            ("H", "O"), ("I", "M")
        ]
        for src, dest in mapping:
            val = r.iloc[EXCEL_COLS[src]].strip()
            if val:
                queue_update(batch, sheet_row, SHEET_COLS[dest], val)

        # Columna K = nombre de operador
        queue_update(batch, sheet_row, SHEET_COLS["K"], operador_name)
        updates += 1
    # ----------------------------------------

    # Ejecutar en lote para minimizar cuotas
    if batch:
        ws.batch_update(batch, value_input_option="USER_ENTERED")
    print(f"✔️  {path.relative_to(BASE_DIR)}: {updates} filas actualizadas.")

def main():
    ws, sheet_data = load_sheet()
    row_index = build_index(sheet_data)

    # Recorre todas las carpetas OPERADOR_*/ y sus *_ultimate.xlsx
    for xlsx in BASE_DIR.rglob("OPERADOR_*/*_ultimate.xlsx"):
        try:
            process_excel(xlsx, 0, ws, sheet_data, row_index)
        except Exception as e:
            print(f"⚠️  Error al procesar {xlsx}: {e}")

if __name__ == "__main__":
    main()

