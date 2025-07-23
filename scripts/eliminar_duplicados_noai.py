import gspread
from google.oauth2.service_account import Credentials
import pandas as pd

# === Configuración ===
SCOPE = ['https://spreadsheets.google.com/feeds',
         'https://www.googleapis.com/auth/spreadsheets',
         'https://www.googleapis.com/auth/drive']
CRED_FILE = 'config/creds.json'
SPREADSHEET_ID = '1Bw_aZtNDozGD9iRYzhTyg6_5rSLDBUk4Ahp5tq_lug0'
HOJA_OBJETIVO = 'NO ai'

# === Autenticación moderna ===
credenciales = Credentials.from_service_account_file(CRED_FILE, scopes=SCOPE)
cliente = gspread.authorize(credenciales)

# === Cargar hoja como DataFrame ===
hoja = cliente.open_by_key(SPREADSHEET_ID).worksheet(HOJA_OBJETIVO)
data = hoja.get_all_records()
df = pd.DataFrame(data)

# === Función para contar campos no vacíos ===
def completitud(fila):
    return fila.notna().sum()

# === Crear una clave única por fila ===
# Si hay Documento, se usa como clave primaria. Si no, se genera firma alternativa.
def generar_clave(fila):
    doc = str(fila['Documento']).strip()
    if doc and doc.upper() != 'NAN':
        return f'DOC_{doc}'
    else:
        firma = f"{str(fila['Apellido y Nombre']).strip().upper()}|{str(fila['CELULAR']).strip()}|{str(fila['POSTURA']).strip().upper()}"
        return f'FIRMA_{firma}'

df['CLAVE_UNICA'] = df.apply(generar_clave, axis=1)
df['COMPLETITUD'] = df.apply(completitud, axis=1)

# === Mantener solo la fila más completa para cada clave ===
df_limpio = df.sort_values(by='COMPLETITUD', ascending=False).drop_duplicates(subset='CLAVE_UNICA', keep='first')

# === Eliminar columnas auxiliares ===
df_limpio = df_limpio.drop(columns=['CLAVE_UNICA', 'COMPLETITUD'])

# === Sobrescribir la hoja con los datos filtrados ===
hoja.clear()
hoja.update([df_limpio.columns.values.tolist()] + df_limpio.values.tolist())

print(f"Filas originales: {len(df)}")
print(f"Filas luego de eliminar duplicados: {len(df_limpio)}")

