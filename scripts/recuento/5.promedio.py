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
    "/home/hiddenroute/Escritorio/proyecto_datos/outputs/promedios_columna_M.txt"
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

# crear sumadores y contadores por localidad
sumas_localidad = defaultdict(float)
conteos_localidad = defaultdict(int)

# procesar filas
for row in data[1:]:  # saltar cabecera
    if len(row) > 6 and row[6].strip():  # solo filas con localidad
        localidad = row[6].strip().upper()
        if len(row) > 12 and row[12].strip():
            try:
                valor = float(row[12].strip())
                sumas_localidad[localidad] += valor
                conteos_localidad[localidad] += 1
            except ValueError:
                continue  # ignorar valores no numéricos en columna m

# guardar promedios en archivo
with open(OUTPUT_FILE, 'w') as f:
    f.write("Promedio de columna M por localidad:\n")
    for localidad in sumas_localidad:
        suma = sumas_localidad[localidad]
        conteo = conteos_localidad[localidad]
        promedio = suma / conteo if conteo > 0 else 0
        f.write(f"{localidad}: Promedio = {promedio:.2f} (Total registros válidos: {conteo})\n")

# mostrar promedios
print("Promedio de columna M por localidad:\n")
for localidad in sumas_localidad:
    suma = sumas_localidad[localidad]
    conteo = conteos_localidad[localidad]
    promedio = suma / conteo if conteo > 0 else 0
    print(f"{localidad}: Promedio = {promedio:.2f} (Total registros válidos: {conteo})")

print(f"\nResultados guardados en {OUTPUT_FILE}")
