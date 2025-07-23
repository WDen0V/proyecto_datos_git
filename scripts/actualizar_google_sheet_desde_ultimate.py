#!/usr/bin/env python3
"""
actualizar_google_sheet_desde_ultimate.py
----------------------------------------

1) Recorre /DELIRIUM/OPERADOR_*/**/*_ultimate.xlsx
2) Por cada fila del Excel busca coincidencia en Columna B de la planilla remota
3) Si en la planilla remota la Columna J está vacía ·→ copia:
      G → S,  I → M,  H → O,  E → J,  F → L,  y en K el nombre del operador
4) Hace todo en memoria; luego envía un único batch_update
   (seguro para cuotas y más rápido).

Uso:
  python3 actualizar_google_sheet_desde_ultimate.py \
      --base-dir "/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM" \
      --sheet-key "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ" \
      --worksheet "BAJA"              # opcional; por defecto la primera
      --dry-run                       # opcional; no escribe, solo muestra resumen
"""

import argparse
import os
import re
import sys
from collections import defaultdict

import pandas as pd
from google.oauth2.service_account import Credentials
import gspread
from gspread.utils import rowcol_to_a1

# ---------- Parámetros CLI ----------
parser = argparse.ArgumentParser(description="Sincroniza datos Ultimate → Google Sheet",
                                 formatter_class=argparse.ArgumentDefaultsHelpFormatter)
parser.add_argument("--base-dir", required=True,
                    help="Carpeta donde viven los subdirectorios OPERADOR_*")
parser.add_argument("--sheet-key", required=True,
                    help="Key de la planilla destino (lo que va después de /d/ y antes de /edit)")
parser.add_argument("--worksheet", default=None,
                    help="Nombre de la hoja dentro del Spreadsheet (por defecto la primera)")
parser.add_argument("--creds", default="config/creds.json",
                    help="Credenciales de cuenta de servicio")
parser.add_argument("--dry-run", action="store_true",
                    help="No escribe en Google Sheets, solo muestra qué haría")
args = parser.parse_args()

# ---------- Autenticación Google ----------
scope = ["https://www.googleapis.com/auth/spreadsheets",
         "https://www.googleapis.com/auth/drive"]
creds = Credentials.from_service_account_file(args.creds, scopes=scope)
gc = gspread.authorize(creds)

sh = gc.open_by_key(args.sheet_key)
ws = sh.worksheet(args.worksheet) if args.worksheet else sh.get_worksheet(0)

print(f"▶ Trabajando sobre hoja «{ws.title}» del spreadsheet {args.sheet_key}")

# ---------- Descargar planilla remota ----------
remote_values = ws.get_all_values()            # lista de listas
if not remote_values:
    sys.exit("❌ La hoja está vacía; aborto.")

header = remote_values[0]
data_rows = remote_values[1:]                  # sin encabezado
row_offset = 2                                 # la primera fila de datos es la 2

# índice rápido: DNI (col B, índice 1) → nº de fila en Sheets
idx_remote = {}
for i, row in enumerate(data_rows):
    key = row[1].strip()                       # columna B
    if key:
        idx_remote[key] = i + row_offset       # nº real de fila en Sheets

# ---------- Preparar actualizaciones ----------
updates = defaultdict(dict)                    # fila → {col: nuevo_valor}

def queue_update(sheet_row: int, col_letter: str, value):
    """Acumula cambios para un batch_update posterior"""
    if value is None:
        value = ""
    updates[sheet_row][col_letter] = str(value).strip()

def remote_cell_empty(sheet_row: int, col_letter: str) -> bool:
    """True si la celda <fila, columna> en rem_values está vacía o espacios"""
    col_idx = ord(col_letter) - ord("A")
    return len(remote_values[sheet_row - 1][col_idx].strip()) == 0  # -1 porque remote_values incluye header

# ---------- Recorrer archivos Excel ----------
for root, _, files in os.walk(args.base_dir):
    for fname in files:
        if not fname.endswith("_ultimate.xlsx"):
            continue
        if not fname.startswith("OPERADOR_"):
            continue

        operador = re.sub(r"^OPERADOR_|_ultimate\.xlsx$", "", fname, flags=re.IGNORECASE)
        path_xlsx = os.path.join(root, fname)
        print(f"··· Procesando {path_xlsx}")

        # Leemos Excel SIN encabezados para usar índices de columna (0=A, 1=B, ...)
        try:
            df = pd.read_excel(path_xlsx, header=None, dtype=str).fillna("")
        except Exception as e:
            print(f"⚠️  Error leyendo {fname}: {e}")
            continue

        for _, row in df.iterrows():
            dni = row[1].strip()               # columna B
            if not dni:
                continue

            sheet_row = idx_remote.get(dni)
            if not sheet_row:
                # DNI no existe en planilla → se ignora
                continue

            # ¿Columna J vacía en planilla?
            if not remote_cell_empty(sheet_row, "J"):
                # Ya tiene datos → no sobrescribo
                continue

            # Columna J está vacía → preparo actualizaciones
            queue_update(sheet_row, "S", row[6])  # G → S
            queue_update(sheet_row, "M", row[8])  # I → M
            queue_update(sheet_row, "O", row[7])  # H → O
            queue_update(sheet_row, "J", row[4])  # E → J
            queue_update(sheet_row, "L", row[5])  # F → L
            queue_update(sheet_row, "K", operador)  # operador → K

# ---------- Enviar a Google Sheets ----------
if not updates:
    print("✅ No hay actualizaciones pendientes.")
    sys.exit(0)

print(f"🔎 Se encontraron {sum(len(v) for v in updates.values())} celdas a actualizar "
      f"en {len(updates)} filas.")

if args.dry_run:
    print("🛈 --dry-run activado → no se realizan cambios.\n"
          "   Resumen de la primera fila que se actualizaría:")
    sample_row, sample_changes = next(iter(updates.items()))
    for col, val in sample_changes.items():
        print(f"   Fila {sample_row} · Col {col} → «{val}»")
    sys.exit(0)

# Construir request batch_update
requests = []
for row_num, changes in updates.items():
    # Se podrían agrupar columnas contiguas, pero con pocas celdas no aporta mucho
    for col_letter, value in changes.items():
        a1 = f"{col_letter}{row_num}"
        requests.append({"range": a1, "values": [[value]]})

# Google permite hasta 500 rangos por llamada; partimos si hace falta
CHUNK = 450
for i in range(0, len(requests), CHUNK):
    ws.batch_update(requests[i:i + CHUNK], value_input_option="USER_ENTERED")

print("✅ Sincronización completada correctamente.")

