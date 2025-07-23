#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje
# -*- coding: utf-8 -*-
"""quick_audit.py – semáforo express"""

import glob, os, pandas as pd, re
from collections import Counter
from datetime import datetime

CSV_BAUX = "../data/base_BAUX.csv"
LOG_DIR  = "../logs"

def leer_ultimo_log():
    logs = sorted(glob.glob(os.path.join(LOG_DIR, "subir_lote_*.txt")))
    if not logs:
        return None, 0
    ultimo = logs[-1]
    with open(ultimo, encoding="utf-8") as f:
        texto = f.read()
    m = re.search(r"Subidos\s+:\s+(\d+)", texto)
    subidos = int(m.group(1)) if m else 0
    return ultimo, subidos

def main():
    df = pd.read_csv(CSV_BAUX).fillna("")
    df["DNI"] = df["DNI"].astype(str).str.split(".").str[0].str.strip()

    estados = df["CARGADO FORMS"].str.upper().str.strip()
    pendientes = estados.isin(["", "FALTA CARGAR"]).sum()
    espera     = (estados == "A LA ESPERA DE CARGA").sum()
    cargados   = (estados == "CARGADO").sum()
    otros      = len(df) - pendientes - espera - cargados

    dup = (df["DNI"].value_counts() > 1).sum()

    log_path, ult_subidos = leer_ultimo_log()

    print("\n╔═════════════════════ QUICK AUDIT ═════════════════════╗")
    print(f"📅 {datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"📄 base_BAUX.csv filas ............... {len(df)}")
    print(f"   – Pendientes (vacío / FALTA) ...... {pendientes}")
    print(f"   – A LA ESPERA DE CARGA ............ {espera}")
    print(f"   – CARGADO ......................... {cargados}")
    if otros:
        print(f"   – Otros valores ................... {otros}")
    print(f"🔍 DNIs duplicados en BAUX ............ {dup}")
    if log_path:
        print(f"📝 Último log: {os.path.basename(log_path)}")
        print(f"   – Subidos en ese lote ............. {ult_subidos}")
    else:
        print("📝 No se encontró ningún log de subir_lote.py")
    print("╚═══════════════════════════════════════════════════════╝\n")

if __name__ == "__main__":
    main()
