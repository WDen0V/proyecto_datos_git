#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje
# -*- coding: utf-8 -*-

"""
procesar.py
-----------
1. Lee data/base_A.csv (descargada desde la hoja BASE de A)
2. Añade columna row_base (fila real en Sheets)
3. Carga todo en la BD SQLite (tabla base_a)
4. Crea data/base_BAUX.csv con:
      - ¿APOYA? no vacío
      - CARGADO FORMS vacío   o  "FALTA CARGAR"
"""

import pandas as pd
import sqlite3
import warnings

CSV_PATH = "../data/base_A.csv"
DB_PATH  = "../db/datos_local.db"
BAUX_OUT = "../data/base_BAUX.csv"

warnings.simplefilter("ignore", category=pd.errors.DtypeWarning)

# ──────────────────────────────────────────────────────────────
def cargar_csv_en_sqlite():
    """Relee base_A.csv, agrega row_base y carga todo en SQLite."""
    df = pd.read_csv(CSV_PATH).fillna("")
    # +2 porque en Sheets la primera fila es encabezado y la numeración empieza en 1
    df.insert(0, "row_base", df.index + 2)

    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    cols_sql = ", ".join([f'"{c}" TEXT' for c in df.columns])
    cur.execute("DROP TABLE IF EXISTS base_a")
    cur.execute(f"CREATE TABLE base_a ({cols_sql})")
    df.to_sql("base_a", conn, if_exists="append", index=False)

    conn.commit()
    conn.close()
    print("✅ Datos cargados en tabla base_a (SQLite)")

# ──────────────────────────────────────────────────────────────
def generar_baux():
    """
    Filtra registros «pendientes» y guarda base_BAUX.csv
    Condición:
        - ¿APOYA? no vacío
        - CARGADO FORMS en {"", "FALTA CARGAR"}
    """
    df = pd.read_csv(CSV_PATH).fillna("")
    df.insert(0, "row_base", df.index + 2)  # por si se llama sin SQLite

    estado = df["CARGADO FORMS"].str.upper().str.strip()
    pendientes = estado.isin(["", "FALTA CARGAR"])

    df_filtrado = df[
        (df["¿APOYA?"].astype(str).str.strip() != "") &
        pendientes
    ]

    df_filtrado.to_csv(BAUX_OUT, index=False, encoding="utf-8-sig")
    print(f"✅ {len(df_filtrado)} registros derivados a {BAUX_OUT}")

# ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    cargar_csv_en_sqlite()
    generar_baux()
