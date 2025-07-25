import gspread
from google.oauth2.service_account import Credentials
from collections import Counter

# credenciales
creds_path = '/home/hiddenroute/Escritorio/proyecto_datos/config/creds.json'
scopes = ['https://www.googleapis.com/auth/spreadsheets']
creds = Credentials.from_service_account_file(creds_path, scopes=scopes)
gc = gspread.authorize(creds)

# id y hoja
spreadsheet_id = '11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ'
worksheet_name = 'BASE'

# abrir archivo y hoja
wb = gc.open_by_key(spreadsheet_id)
ws = wb.worksheet(worksheet_name)
data = ws.get_all_values()

# extraer columna j (índice 9), omitir encabezado
columna_J = [row[9].strip().lower() for row in data[1:] if len(row) > 9 and row[9].strip() != '']

# contar frecuencia de cada valor completo no vacío
contador = Counter(columna_J)

# mostrar resultados
print("frecuencia de valores en ¿Contactado?:\n")
for valor, frecuencia in contador.most_common():
    print(f"{valor}: {frecuencia}")


