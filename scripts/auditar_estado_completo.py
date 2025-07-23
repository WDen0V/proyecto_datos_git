#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje
# -*- coding: utf-8 -*-

"""
auditar_estado_completo.py
──────────────────────────
► Qué hace
  1) Conecta a la hoja BASE (archivo A) y obtiene:
       • DNI
       • CARGADO FORMS
  2) Conecta a la hoja FORMSSSSS (archivo BAUX) y obtiene:
       • DNI
  3) Lee data/base_BAUX.csv
  4) Calcula:
       • Distribución de valores en CARGADO FORMS
       • Cuántos DNIs hay vacíos en cada fuente
       • Cuántos DNIs de FORMSSSSS están marcados / NO marcados como CARGADO
       • Duplicados dentro de FORMSSSSS
  5) Exporta un CSV detallado: outputs/auditoria_estado_<fecha>.csv
"""

import os
from datetime import datetime
import pandas as pd
from collections import Counter
from utils import conectar_gspread

# ─────────── IDs y nombres de hojas ──────────────────────────
BAUX_ID        = "1Bw_aZtNDozGD9iRYzhTyg6_5rSLDBUk4Ahp5tq_lug0"
HOJA_FORMSSSSS = "FORMSSSSS"

BASE_ID        = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
HOJA_BASE      = "BASE"

CSV_BAUX_PATH  = "../data/base_BAUX.csv"
OUT_DIR        = "../outputs"

def main():
    gs = conectar_gspread()

    # 1) BASE
    print("📥 Leyendo hoja BASE…")
    hoja_base = gs.open_by_key(BASE_ID).worksheet(HOJA_BASE)
    base_vals = hoja_base.get_all_values()
    base_header = base_vals[0]
    col_dni_base    = 1   # B
    col_estado_base = 16  # Q

    base_info = [
        {
            "DNI": str(f[col_dni_base]).strip(),
            "ESTADO": f[col_estado_base].strip().upper() if len(f) > col_estado_base else ""
        }
        for f in base_vals[1:]
    ]
    df_base = pd.DataFrame(base_info)

    # 2) FORMSSSSS
    print("📥 Leyendo hoja FORMSSSSS…")
    hoja_forms = gs.open_by_key(BAUX_ID).worksheet(HOJA_FORMSSSSS)
    forms_vals = hoja_forms.get_all_records()
    df_forms   = pd.DataFrame(forms_vals)
    if "Documento" in df_forms.columns:
        df_forms["DNI"] = df_forms["Documento"].astype(str).str.strip()
    elif "DNI" in df_forms.columns:
        df_forms["DNI"] = df_forms["DNI"].astype(str).str.strip()
    else:
        raise RuntimeError("No se encontró columna DNI/Documento en FORMSSSSS")

    # 3) BAUX CSV
    print("📥 Leyendo base_BAUX.csv…")
    df_baux = pd.read_csv(CSV_BAUX_PATH).fillna("")
    df_baux["DNI"] = df_baux["DNI"].astype(str).str.strip()

    # ────────── Distribuciones y contadores ───────────
    dist_base = Counter(df_base["ESTADO"])
    vacios_base = (df_base["DNI"] == "").sum()
    vacios_forms = (df_forms["DNI"] == "").sum()
    vacios_baux  = (df_baux ["DNI"] == "").sum()

    # Mapear estado CARGADO
    base_cargados = set(df_base[df_base["ESTADO"] == "CARGADO"]["DNI"])
    forms_dnis    = set(df_forms["DNI"])

    forms_cargados    = forms_dnis & base_cargados
    forms_no_cargados = forms_dnis - base_cargados

    # Duplicados dentro de FORMSSSSS
    dup_forms = df_forms["DNI"].value_counts()
    dup_forms = dup_forms[dup_forms > 1]

    # ────────── Mostrar resumen en pantalla ───────────
    print("\n========= RESUMEN =========")
    print("Distribución 'CARGADO FORMS' en BASE:")
    for estado, cnt in dist_base.items():
        print(f"  {estado or '[VACÍO]'}: {cnt}")

    print(f"\nDNIs vacíos -> BASE:{vacios_base}  FORMSSSSS:{vacios_forms}  BAUX:{vacios_baux}")
    print(f"DNIs en FORMSSSSS marcados CARGADO en BASE: {len(forms_cargados)}")
    print(f"DNIs en FORMSSSSS SIN marcar CARGADO en BASE: {len(forms_no_cargados)}")
    print(f"DNIs duplicados dentro de FORMSSSSS: {len(dup_forms)}")

    # ────────── CSV de detalle ───────────
    auditoria = []
    for dni in forms_dnis | forms_no_cargados:
        auditoria.append({
            "DNI": dni,
            "EN_FORMSSSSS": "SI",
            "EN_BASE": "SI" if dni in df_base["DNI"].values else "NO",
            "CARGADO_EN_BASE": "SI" if dni in base_cargados else "NO",
            "DUPLICADO_EN_FORMSSSSS": "SI" if dup_forms.get(dni,0)>1 else "NO"
        })
    df_audit = pd.DataFrame(auditoria).sort_values("DNI")

    os.makedirs(OUT_DIR, exist_ok=True)
    fname = f"auditoria_estado_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.csv"
    out_path = os.path.join(OUT_DIR, fname)
    df_audit.to_csv(out_path, index=False, encoding="utf-8-sig")

    print(f"\n📄 Archivo de auditoría generado en:\n{out_path}")
    print("============================")

if __name__ == "__main__":
    main()
