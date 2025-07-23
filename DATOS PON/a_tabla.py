#!/usr/bin/env python3
# a_tabla.py — Lee datos.txt y genera datos.xlsx

import pandas as pd

def main():
    # Rutas de entrada y salida
    input_file = r"/home/hiddenroute/Escritorio/proyecto_datos/DATOS PON/datos.txt"
    output_file = r"/home/hiddenroute/Escritorio/proyecto_datos/DATOS PON/datos.xlsx"

    # 1. Leer el TXT (tab‐delimitado) sin encabezado
    df = pd.read_csv(
        input_file,
        sep="\t",
        header=None,
        names=[
            "Nombre y Apellido",
            "DNI",
            "TELÉFONO",
            "LOCALIDAD",
            "¿SE ENTABLÓ CONTACTO?",
            "¿APOYA?",
            "OBSERVACIONES",
            "FECHA LLAMADO",
            "CANTIDAD"
        ],
        dtype=str,
        keep_default_na=False
    )

    # 2. Eliminar filas que solo contienen un número en "Nombre y Apellido"
    mask_linea = df["Nombre y Apellido"].str.fullmatch(r"\d+")
    df = df[~mask_linea]

    # 3. Eliminar columnas totalmente vacías (por si quedaron)
    df = df.dropna(axis=1, how="all")

    # 4. Exportar a Excel
    df.to_excel(output_file, index=False)
    print(f"✔ Archivo Excel generado en:\n  {output_file}")

if __name__ == "__main__":
    main()

