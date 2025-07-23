#!/usr/bin/env python3
"""
Elimina filas duplicadas por columna B (índice 1) en cada *_ultimate.xlsx*
ubicado de forma recursiva bajo el directorio base.

Requisitos:
  pip install pandas openpyxl
"""

import argparse
from pathlib import Path
import sys
import pandas as pd

KEY_IDX = 1                # columna B (0-based)
SHEET_FILTER = None        # None = todas las hojas

def deduplicar_archivo(xlsx_path: Path, backup=True, verbose=True):
    """Elimina duplicados por columna B en todas las hojas del libro."""
    if backup:
        bak = xlsx_path.with_suffix(".bak.xlsx")
        xlsx_path.replace(bak)            # renombrado → backup
        origen = bak
    else:
        origen = xlsx_path

    hojas = pd.read_excel(origen, sheet_name=None, dtype=str, engine="openpyxl")
    eliminadas_total = 0

    for nombre_hoja, df in hojas.items():
        if SHEET_FILTER and nombre_hoja not in SHEET_FILTER:
            continue
        if df.shape[1] <= KEY_IDX:
            if verbose:
                print(f"  – {xlsx_path.name} › {nombre_hoja}: < 2 columnas, se salta.")
            continue

        key_col = df.columns[KEY_IDX]
        antes = len(df)
        df = df.drop_duplicates(subset=key_col, keep="first")
        eliminadas_total += antes - len(df)
        hojas[nombre_hoja] = df

    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        for nombre_hoja, df in hojas.items():
            df.to_excel(writer, sheet_name=nombre_hoja, index=False)

    if verbose:
        print(f"✔️  {xlsx_path.name}: {eliminadas_total} filas duplicadas eliminadas.")

def recorrer_directorio(base_dir: Path, backup: bool):
    if not base_dir.is_dir():
        sys.exit(f"Ruta no encontrada: {base_dir}")
    archivos = list(base_dir.rglob("*_ultimate.xlsx"))
    if not archivos:
        print("No se encontraron archivos *_ultimate.xlsx")
        return
    for x in archivos:
        deduplicar_archivo(x, backup=backup)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Eliminar duplicados por columna B en *_ultimate.xlsx")
    ap.add_argument("--base", default="/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM/",
                    help="Directorio base con subcarpetas que contienen *_ultimate.xlsx")
    ap.add_argument("--sin-backup", action="store_true",
                    help="Sobrescribe sin crear .bak.xlsx")
    args = ap.parse_args()
    recorrer_directorio(Path(args.base).expanduser(), backup=not args.sin_backup)

