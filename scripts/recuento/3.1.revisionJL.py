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
    "/home/hiddenroute/Escritorio/proyecto_datos/outputs/violaciones_regla.txt"
)

# --- AUTENTICACIÓN ---
gc = gspread.service_account(filename=CREDENTIALS_FILE)

# abrir hoja
try:
    ws = gc.open_by_key(SPREADSHEET_ID).worksheet(WORKSHEET_NAME)
except gspread.exceptions.SpreadsheetNotFound:
    print(f"No se encontró el spreadsheet con id {SPREADSHEET_ID}. Verifica el id y los permisos.")
    exit()
except gspread.exceptions.WorksheetNotFound:
    print(f"No se encontró la hoja '{WORKSHEET_NAME}' en el spreadsheet. Verifica el nombre de la hoja.")
    exit()

# obtener datos
data = ws.get_all_values()

# lista para guardar los datos de las columnas implicadas que no cumplen la regla
violaciones = []

# verificar regla y recolectar datos
for row in data[1:]:  # saltar la cabecera
    if len(row) >= 12:  # asegurarse de que haya suficientes columnas (índice 11 para columna l)
        valor_j = row[9].strip().lower()  # índice 9 para columna j (0-based)
        valor_l = row[11].strip()  # índice 11 para columna l (0-based)
        valor_b = row[1].strip()  # índice 1 para columna b (0-based)
        
        if valor_j in ["no", "invalido"] and valor_l != "":
            violaciones.append({
                "columna_b": valor_b,
                "columna_j": valor_j,
                "columna_l": valor_l
            })

# guardar las violaciones en el archivo de salida
with open(OUTPUT_FILE, 'w') as f:
    f.write("violaciones de la regla:\n")
    f.write("columna_b | columna_j | columna_l\n")
    f.write("-" * 40 + "\n")
    for violacion in violaciones:
        f.write(f"{violacion['columna_b']} | {violacion['columna_j']} | {violacion['columna_l']}\n")

print(f"se encontraron {len(violaciones)} violaciones. los detalles se han guardado en {OUTPUT_FILE}.")
