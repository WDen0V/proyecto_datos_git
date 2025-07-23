#!/usr/bin/env python3
"""
Elimina filas de *_ultimate.xlsx* donde las columnas E, F y G
(índices 4,5,6) estén simultáneamente vacías.

Requisitos:
  pip install pandas openpyxl
"""

import argparse
from pathlib import Path
import sys
import pandas as pd

COL_IDX = [4, 5, 6]        # E, F, G en 0-based
SHEET_FILTER = None        # None = todas las hojas

def limpiar_archivo(xlsx_path: Path, backup=True, verbose=True):
    """Borra filas con NaN en E+F+G y vuelve a grabar el archivo."""
    if backup:
        bak = xlsx_path.with_suffix(".bak.xlsx")
        xlsx_path.replace(bak)
        origen = bak
    else:
        origen = xlsx_path

    hojas = pd.read_excel(origen, sheet_name=None, dtype=str, engine="openpyxl")
    eliminadas_total = 0

    for hoja, df in hojas.items():
        if SHEET_FILTER and hoja not in SHEET_FILTER:
            continue
        if df.shape[1] <= max(COL_IDX):
            if verbose:
                print(f"  – {xlsx_path.name} › {hoja}: tiene < 7 columnas, se salta.")
            continue

        col_subset = [df.columns[i] for i in COL_IDX]
        antes = len(df)
        df = df.dropna(subset=col_subset, how="all")
        eliminadas_total += antes - len(df)
        hojas[hoja] = df

    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        for hoja, df in hojas.items():
            df.to_excel(writer, sheet_name=hoja, index=False)

    if verbose:
        print(f"✔️  {xlsx_path.name}: {eliminadas_total} filas eliminadas.")

def recorrer_directorio(base_dir: Path, backup: bool):
    if not base_dir.is_dir():
        sys.exit(f"Ruta no encontrada: {base_dir}")
    for x in base_dir.rglob("*_ultimate.xlsx"):
        limpiar_archivo(x, backup=backup)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Limpiar filas (E,F,G vacías) en *_ultimate.xlsx")
    ap.add_argument("--base", default="/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM/",
                    help="Directorio base con subcarpetas *_ultimate.xlsx")
    ap.add_argument("--sin-backup", action="store_true",
                    help="Sobrescribe sin dejar copia .bak.xlsx")
    args = ap.parse_args()
    recorrer_directorio(Path(args.base).expanduser(), backup=not args.sin_backup)

