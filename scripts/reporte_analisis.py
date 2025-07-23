from _env_setup import *  # auto-blindaje
import gspread
from google.oauth2.service_account import Credentials
import unicodedata
import re
from collections import Counter, defaultdict

# === CONFIGURACIÓN ===
RUTA_CREDENCIALES = '../config/creds.json'
SPREADSHEET_ID = '11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ'
HOJA = 'BASE'

# === AUTENTICACIÓN ===
scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
creds = Credentials.from_service_account_file(RUTA_CREDENCIALES, scopes=scopes)
gc = gspread.authorize(creds)

# === CARGA DE DATOS ===
ws = gc.open_by_key(SPREADSHEET_ID).worksheet(HOJA)
data = ws.get_all_values()

# === FUNCIONES DE APOYO ===
def normalizar(texto):
    if not texto:
        return ''
    texto = texto.lower()
    texto = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode('utf-8')
    texto = re.sub(r'[^\w\s]', '', texto)
    texto = re.sub(r'\s+', ' ', texto).strip()
    return texto

# === ANÁLISIS ===

# 1. Frecuencia de palabras en columna L
col_L = [row[11] if len(row) > 11 else '' for row in data[1:]]
col_L_norm = [normalizar(t) for t in col_L]
contador_palabras = Counter()
for texto in col_L_norm:
    contador_palabras.update(texto.split())
print("=== Frecuencia de palabras en columna L ===")
for palabra, freq in contador_palabras.most_common():
    print(f"{palabra}: {freq}")
print(f"\nTotal de palabras distintas: {len(contador_palabras)}")

# Guardar a archivo
with open('../outputs/frecuencias_columna_L.txt', 'w', encoding='utf-8') as f:
    for palabra, freq in contador_palabras.most_common():
        f.write(f"{palabra}: {freq}\n")
    f.write(f"\nTotal de palabras distintas: {len(contador_palabras)}\n")

# 2. Recuento de valores en columna J
col_J = [row[9].strip().lower() for row in data[1:] if len(row) > 9 and row[9].strip()]
contador_j = Counter(col_J)
print("\n=== Frecuencia de valores en columna J ===")
for val, freq in contador_j.most_common():
    print(f"{val}: {freq}")
print(f"\nTotal de valores distintos: {len(contador_j)}")

# 3. Porcentaje de SI / NO por localidad (columna L)
conteo_localidad = defaultdict(lambda: {'SI': 0, 'NO': 0, 'TOTAL': 0})
for row in data[1:]:
    if len(row) > 6 and row[6].strip():
        loc = row[6].strip().upper()
        postura = row[11].strip().upper() if len(row) > 11 else ''
        if postura in ['SI', 'NO']:
            conteo_localidad[loc][postura] += 1
            conteo_localidad[loc]['TOTAL'] += 1
print("\n=== Porcentaje de SI/NO por localidad ===")
for loc, c in conteo_localidad.items():
    total = c['TOTAL']
    print(f"{loc}: SI={c['SI']/total*100:.2f}%, NO={c['NO']/total*100:.2f}% (Total: {total})")

# 4. Promedio columna M por localidad
suma_m = defaultdict(float)
conteo_m = defaultdict(int)
for row in data[1:]:
    if len(row) > 6 and row[6].strip():
        loc = row[6].strip().upper()
        if len(row) > 12 and row[12].strip():
            try:
                val = float(row[12].strip())
                suma_m[loc] += val
                conteo_m[loc] += 1
            except ValueError:
                continue
print("\n=== Promedio de columna M por localidad ===")
for loc in suma_m:
    promedio = suma_m[loc] / conteo_m[loc] if conteo_m[loc] else 0
    print(f"{loc}: Promedio = {promedio:.2f} (Total válidos: {conteo_m[loc]})")

# 5. Suma total de columna H
suma_h = 0
for row in data[1:]:
    if len(row) > 7 and row[7].strip():
        try:
            suma_h += float(row[7].strip())
        except ValueError:
            continue
print(f"\n=== Suma total de columna H: {suma_h} ===")
