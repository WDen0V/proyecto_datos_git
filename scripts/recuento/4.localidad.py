from pathlib import Path
import gspread
from collections import defaultdict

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

# abrir spreadsheet y hoja BASE
try:
    spreadsheet = gc.open_by_key(SPREADSHEET_ID)
except gspread.exceptions.SpreadsheetNotFound:
    print(f"No se encontró el spreadsheet con id {SPREADSHEET_ID}. Verifica el id y los permisos.")
    exit()

try:
    ws = spreadsheet.worksheet(WORKSHEET_NAME)
except gspread.exceptions.WorksheetNotFound:
    print(f"No se encontró la hoja '{WORKSHEET_NAME}' en el spreadsheet. Verifica el nombre de la hoja.")
    exit()

# obtener todos los datos
data = ws.get_all_values()

# crear contadores
conteo_localidad = defaultdict(lambda: {'SI': 0, 'NO': 0, 'TOTAL': 0})

# procesar filas
for row in data[1:]:  # saltar cabecera
    if len(row) > 6 and row[6].strip():  # solo filas con localidad
        localidad = row[6].strip().upper()
        postura = row[11].strip().upper() if len(row) > 11 and row[11].strip() else ''

        if postura in ['SI', 'NO']:
            conteo_localidad[localidad][postura] += 1
            conteo_localidad[localidad]['TOTAL'] += 1

# guardar resultados en archivo
with open(OUTPUT_FILE, 'w') as f:
    f.write("Porcentaje de 'SI' y 'NO' por localidad (columna L):\n")
    for localidad, conteos in conteo_localidad.items():
        total = conteos['TOTAL']
        porcentaje_si = (conteos['SI'] / total * 100) if total > 0 else 0
        porcentaje_no = (conteos['NO'] / total * 100) if total > 0 else 0
        f.write(f"{localidad}: SI={porcentaje_si:.2f}%, NO={porcentaje_no:.2f}% (Total: {total})\n")

# mostrar resultados
print("Porcentaje de 'SI' y 'NO' por localidad (columna L):\n")
for localidad, conteos in conteo_localidad.items():
    total = conteos['TOTAL']
    porcentaje_si = (conteos['SI'] / total * 100) if total > 0 else 0
    porcentaje_no = (conteos['NO'] / total * 100) if total > 0 else 0
    print(f"{localidad}: SI={porcentaje_si:.2f}%, NO={porcentaje_no:.2f}% (Total: {total})")

print(f"\nResultados guardados en {OUTPUT_FILE}")
