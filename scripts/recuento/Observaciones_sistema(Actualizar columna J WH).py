###actualizar en algun momento con WH columna J






from pathlib import Path

import gspread
from collections import Counter

# --- CONFIGURACIÓN ---
CREDENTIALS_FILE = Path(
    "/home/hiddenroute/Escritorio/proyecto_datos/config/creds.json"
)
SPREADSHEET_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
WORKSHEET_NAME = "BASE"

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

# índices de columnas según Excel (convertidos a 0-based)
idx_J = 9  # columna J
idx_L = 11  # columna L
idx_P = 15  # columna P

# generar nuevas observaciones y llevar conteo
nuevas_observaciones = []
conteo = Counter()

for i, row in enumerate(data[1:], start=2):  # saltar cabecera, empezar en fila 2
    val_J = row[idx_J].strip().upper() if len(row) > idx_J else ""
    val_L = row[idx_L].strip().upper() if len(row) > idx_L else ""

    # regla 1: prioriza L
    if val_L == "SI":
        observacion = "POSITIVO"
    elif val_L == "NO":
        observacion = "NEGATIVO"
    else:
        if val_J == "INVALIDO":
            observacion = "INVALIDO"
        elif val_J == "NO":
            observacion = "NO HUBO CONTACTO"
        elif val_J == "SI":
            observacion = "FALTA POSTURA"
        else:
            observacion = ""

    nuevas_observaciones.append([observacion])
    conteo[observacion] += 1

# preparar batch_update
rango_destino = f"P2:P{len(data)}"  # actualizar desde P2 hasta el final de los datos

try:
    ws.update(rango_destino, nuevas_observaciones)
except Exception as e:
    print(f"Error al actualizar el spreadsheet: {str(e)}")
    exit()

# mostrar resumen
print("✅ Corrección completada.")
print("Resumen de observaciones aplicadas:")
for obs, cant in sorted(conteo.items()):
    etiqueta = obs if obs else "(vacío)"
    print(f"- {etiqueta}: {cant} registros")
