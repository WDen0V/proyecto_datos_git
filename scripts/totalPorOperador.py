import pandas as pd
from pathlib import Path

# Ruta a la carpeta donde están los archivos
ruta_data = Path("/home/hiddenroute/Escritorio/data/")

# Buscar archivo que empiece con "resumen_diario" y termine en .xlsx
archivos = list(ruta_data.glob("resumen_diario*.xlsx"))
if not archivos:
    raise FileNotFoundError("No se encontró ningún archivo que empiece con 'resumen_diario' en la carpeta.")

archivo = archivos[0]  # Tomamos el primero encontrado

# Leer la hoja "RESUMEN"
df = pd.read_excel(archivo, sheet_name="RESUMEN")

# Normalizar columna "ASIGNADO A" (columna B, índice 1)
df.iloc[:, 1] = df.iloc[:, 1].astype(str).str.replace(" ", "_")

# Calcular suma fila por fila de columnas D a H (índices 3 a 7)
df["TOTAL_FILA"] = df.iloc[:, 3:8].sum(axis=1)

# Crear resumen agrupado por persona (columna B), sumando TOTAL_FILA
resumen = df.groupby(df.columns[1])["TOTAL_FILA"].sum().reset_index()
resumen.columns = [df.columns[1], "TOTAL"]

# Guardar en el mismo archivo: hoja RESUMEN actualizada + nueva hoja "total por persona"
with pd.ExcelWriter(archivo, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
    df.to_excel(writer, sheet_name="RESUMEN", index=False)
    resumen.to_excel(writer, sheet_name="total por persona", index=False)

print(f"✅ Proceso completado. Se actualizó el archivo: {archivo.name}")

