from pathlib import Path

import gspread
from unidecode import unidecode

# --- CONFIGURACIÓN ---
CREDENTIALS_FILE = Path(
    "/home/hiddenroute/Escritorio/proyecto_datos/config/creds.json"
)
SPREADSHEET_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
WORKSHEET_NAME = "BASE"
OUTPUT_FILE = Path(
    "/home/hiddenroute/Escritorio/proyecto_datos/outputs/frecuencias_columna_L.txt"
)

# --- AUTENTICACIÓN ---
gc = gspread.service_account(filename=CREDENTIALS_FILE)

# abrir hoja
ws = gc.open_by_key(SPREADSHEET_ID).worksheet(WORKSHEET_NAME)

# obtener datos de la columna j (notación de excel)
column_j_data = ws.col_values(10)  # 10 es la columna j en notación 1-based de excel

# procesar datos: convertir a minusculas y eliminar acentos
procesada_colj = []
for valor in column_j_data:
    valor_procesado = unidecode(valor.lower().strip())
    procesada_colj.append([valor_procesado])  # se agrega como lista para el formato de gspread

# determinar el rango de la columna j (ejemplo: j1:j100)
num_filas = len(procesada_colj)
rango_actualizacion = f'J1:J{num_filas}'

# actualizar solo la columna j usando argumentos con nombre para evitar el warning
ws.update(range_name=rango_actualizacion, values=procesada_colj)

print(f"se han actualizado {num_filas} celdas en la columna ¿Contactado?.")
