#!/usr/bin/env python3
# a_tabla_final.py — parsea datos.txt con ruido y genera datos.xlsx

import pandas as pd

COLUMNAS = [
    "Nombre y Apellido",
    "DNI",
    "TELÉFONO",
    "LOCALIDAD",
    "¿SE ENTABLÓ CONTACTO?",
    "¿APOYA?",
    "OBSERVACIONES",
    "FECHA LLAMADO",
    "CANTIDAD"
]

def clean_line(line: str) -> str:
    """
    Elimina BOMs y zero-width spaces, y recorta el salto de línea.
    """
    return (line
            .replace('\ufeff','')
            .replace('\u200b','')  # zero‐width space
            .rstrip('\n')
           )

def parse_file(path: str) -> pd.DataFrame:
    rows = []
    with open(path, encoding='utf-8') as f:
        for raw in f:
            text = clean_line(raw)
            if not text.strip():
                continue
            parts = text.split('\t')

            # 1) Elimina tabs vacíos al inicio
            while parts and parts[0].strip()=='':
                parts.pop(0)

            # 2) Ignora líneas “solo índice”
            if len(parts)==1 and parts[0].isdigit():
                continue
            # 3) Si el primer campo numérico, también es índice
            if parts and parts[0].isdigit():
                continue

            # 4) Normaliza espacios en campos
            parts = [p.strip() for p in parts]

            # 5) Rellena/corta para 9 columnas
            if len(parts) < len(COLUMNAS):
                parts += [''] * (len(COLUMNAS) - len(parts))
            else:
                parts = parts[:len(COLUMNAS)]

            rows.append(parts)

    return pd.DataFrame(rows, columns=COLUMNAS)


def main():
    input_txt  = "datos.txt"
    output_xlsx = "datos.xlsx"

    df = parse_file(input_txt)
    print(f"⚡ Filas parseadas: {len(df)}")
    # Opcional: ver primeras 5
    print(df.head(5).to_string(index=False))

    df.to_excel(output_xlsx, index=False)
    print(f"✅ Excel generado en: {output_xlsx}")


if __name__ == "__main__":
    main()

