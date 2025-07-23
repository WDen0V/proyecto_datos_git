#!/usr/bin/env python3
"""
Fusiona, para cada subcarpeta de DELIRIUM, todos los Excel que contenga,
y crea un único archivo <carpeta>_ultimate.xlsx.

Requisitos:
  pip install pandas openpyxl
"""

import argparse
from pathlib import Path
import sys
import pandas as pd

def ler_excel(path: Path) -> dict[str, pd.DataFrame]:
    """Devuelve un dict {nombre_hoja: DataFrame} para cada archivo."""
    try:
        return pd.read_excel(path, sheet_name=None, dtype=str, engine="openpyxl")
    except Exception as e:
        print(f"⚠️  No se pudo leer {path.name}: {e}")
        return {}

def fusion_stack(hojas: list[pd.DataFrame]) -> pd.DataFrame:
    """Apila filas y alinea columnas (outer join)."""
    return pd.concat(hojas, ignore_index=True, sort=False)

def procesar_carpeta(carpeta: Path, modo: str):
    excels = sorted([f for f in carpeta.iterdir() if f.suffix.lower() in {".xlsx", ".xls"}])
    if not excels:
        print(f"— {carpeta.name}: sin Excel, se salta.")
        return

    print(f"→ {carpeta.name}: {len(excels)} archivos…")

    writer_path = carpeta / f"{carpeta.name}_ultimate.xlsx"
    with pd.ExcelWriter(writer_path, engine="openpyxl") as writer:
        if modo == "sheets":
            for f in excels:
                for hoja, df in ler_excel(f).items():
                    df.to_excel(writer, sheet_name=f"{f.stem[:20]}_{hoja[:15]}", index=False)
        else:  # stack
            dataframes = []
            for f in excels:
                for df in ler_excel(f).values():
                    dataframes.append(df)
            fusion_stack(dataframes).to_excel(writer, sheet_name="combined", index=False)

    print(f"✔️  Creado {writer_path}")

def main(base_dir: Path, modo: str):
    if not base_dir.is_dir():
        sys.exit(f"Ruta no encontrada: {base_dir}")
    for sub in sorted([d for d in base_dir.iterdir() if d.is_dir()]):
        procesar_carpeta(sub, modo)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Fusionar Excel por carpeta → *_ultimate.xlsx")
    ap.add_argument("--base", default="/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM/",
                    help="Directorio base con las carpetas a procesar")
    ap.add_argument("--modo", choices=["stack", "sheets"], default="stack",
                    help="stack = una hoja combinada | sheets = una hoja por archivo")
    args = ap.parse_args()
    main(Path(args.base).expanduser(), args.modo)

