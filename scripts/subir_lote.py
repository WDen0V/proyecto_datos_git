#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje
# -*- coding: utf-8 -*-

"""
subir_lote.py
──────────────
[... igual que antes ...]
"""

# ── IMPORTS ──────────────────────────────────────────────────────────
import os
import time
from datetime import datetime
import pandas as pd
from utils import conectar_gspread

try:
    from gspread.cell import Cell
except ImportError:
    from gspread.models import Cell

from gspread.exceptions import APIError

# ── CONFIG ───────────────────────────────────────────────────────────
BAUX_ID         = "1Bw_aZtNDozGD9iRYzhTyg6_5rSLDBUk4Ahp5tq_lug0"
HOJA_FORMSSSSS  = "FORMSSSSS"

BASE_ID         = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
HOJA_BASE       = "BASE"

CSV_BAUX        = "../data/base_BAUX.csv"
LOG_DIR         = "../logs"

COLS_DESTINO = [
    "Apellido y Nombre", "Documento", "CELULAR", "LOCALIDAD", "POSTURA",
    "FORMS", "OBSERVACIONES", "DIRECCIÓN", "ASIGNADO A", "TRASLADO"  # Nueva columna
]

MAPEO = {
    "Apellido y Nombre": "Nombre y Apellido",
    "Documento": "DNI",
    "CELULAR": "TELÉFONO",
    "LOCALIDAD": "LOCALIDAD",
    "POSTURA": "¿APOYA?",
    "OBSERVACIONES": "OBSERVACIONES",
    "DIRECCIÓN": "DIRECCIÓN",
    "ASIGNADO A": "ASIGNADO A",
    "TRASLADO": "TRASLADO"  # Nueva columna
}

# ── HELPERS ──────────────────────────────────────────────────────────
def firma_fila(row: pd.Series) -> str:
    return f"{row.get('Nombre y Apellido','').strip().upper()}|" \
           f"{row.get('TELÉFONO','').strip()}|" \
           f"{row.get('LOCALIDAD','').strip().upper()}"

def normaliza_dni(val):
    if pd.isna(val):
        return ""
    s = str(val).split(".")[0]
    return s.strip()

def abrir_con_reintentos(gc, key, max_retries=5, delay=5):
    for intento in range(max_retries):
        try:
            return gc.open_by_key(key)
        except APIError as e:
            if "503" in str(e) and intento < max_retries - 1:
                print(f"[{intento+1}/{max_retries}] Error 503. Reintentando en {delay}s...")
                time.sleep(delay)
            else:
                raise e

# ── PROCESO PRINCIPAL ────────────────────────────────────────────────
def subir_lote():
    df = pd.read_csv(CSV_BAUX).fillna("")
    df["DNI"] = df["DNI"].apply(normaliza_dni)

    gc = conectar_gspread()
    ws_forms = abrir_con_reintentos(gc, BAUX_ID).worksheet(HOJA_FORMSSSSS)
    ws_base  = abrir_con_reintentos(gc, BASE_ID).worksheet(HOJA_BASE)

    header_forms = ws_forms.row_values(1)
    idx_doc      = header_forms.index("Documento")
    existentes   = set()

    for fila in ws_forms.get_all_values()[1:]:
        dni_cell = fila[idx_doc].strip() if len(fila) > idx_doc else ""
        if dni_cell:
            existentes.add(dni_cell)
        else:
            name = fila[header_forms.index("Apellido y Nombre")].strip().upper()
            tel  = fila[header_forms.index("CELULAR")].strip()
            loc  = fila[header_forms.index("LOCALIDAD")].strip().upper()
            existentes.add(f"{name}|{tel}|{loc}")

    base_dnis = ws_base.col_values(2)  # columna B

    filas_para_forms = []
    celdas_para_base = []
    log_lines = []

    tot = subidos = duplicados = omitidos = 0

    for i, row in df.iterrows():
        tot += 1
        apoyo  = row["¿APOYA?"].strip()
        estado = row["CARGADO FORMS"].strip().upper()

        if not apoyo or estado not in ("", "FALTA CARGAR"):
            omitidos += 1
            continue

        dni = row["DNI"]
        clave = dni if dni else firma_fila(row)

        if clave in existentes:
            duplicados += 1
            continue

        fila_out = []
        for col in COLS_DESTINO:
            if col == "FORMS":
                fila_out.append("")
            else:
                fila_out.append(str(row.get(MAPEO[col], "")))
        filas_para_forms.append(fila_out)
        existentes.add(clave)

        df.at[i, "CARGADO FORMS"] = "A LA ESPERA DE CARGA"

        if dni and dni in base_dnis:
            fila_base_idx = base_dnis.index(dni) + 1
            celdas_para_base.append(Cell(fila_base_idx + 1, 17, "A LA ESPERA DE CARGA"))

        subidos += 1
        log_lines.append(f"✔ {clave}")

    if filas_para_forms:
        ws_forms.append_rows(filas_para_forms, value_input_option="USER_ENTERED")
    if celdas_para_base:
        ws_base.update_cells(celdas_para_base, value_input_option="USER_ENTERED")

    df.to_csv(CSV_BAUX, index=False)

    os.makedirs(LOG_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_path = os.path.join(LOG_DIR, f"subir_lote_{ts}.txt")
    resumen = (
        f"=== SUBIR LOTE {ts} ===\n"
        f"Total leídos: {tot}\n"
        f"Subidos     : {subidos}\n"
        f"Duplicados  : {duplicados}\n"
        f"Omitidos    : {omitidos}\n\n"
        + "\n".join(log_lines)
    )
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(resumen)

    print(resumen)
    print(f"\n📄 Log guardado en {log_path}")

# ── RUN ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    subir_lote()
