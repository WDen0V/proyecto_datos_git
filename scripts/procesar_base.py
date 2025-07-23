import pandas as pd
import unicodedata
from sqlalchemy import create_engine
from collections import Counter
from datetime import datetime
import os

# === CONFIGURACIÓN DE CONEXIÓN ===
DB_USER = 'hiddenroute'
DB_PASS = 'Violetas.0800'
DB_NAME = 'base_A'
DB_HOST = 'localhost'

# Crear conexión con SQLAlchemy
engine = create_engine(f'mysql+mysqlconnector://{DB_USER}:{DB_PASS}@{DB_HOST}/{DB_NAME}')

# === CARGAR CSV LOCAL ===
df = pd.read_csv('base.csv')

# === FUNCIONES AUXILIARES ===
def normalizar_texto(val):
    if pd.isna(val): return ""
    val = str(val).strip().upper()
    val = unicodedata.normalize("NFD", val).encode("ascii", "ignore").decode("utf-8")
    return val

# === NORMALIZAR COLUMNAS CLAVE ===
for col in ['¿SE COMUNICÓ?', 'OPERADOR', '¿APOYA?']:
    if col in df.columns:
        df[col] = df[col].apply(normalizar_texto)

# === CALCULAR COLUMNA RESULTADO ===
errores_logicos = []

def calcular_resultado(row):
    j = row.get('¿SE COMUNICÓ?', '')
    l = row.get('¿APOYA?', '')

    if l == "SI":
        return "POSITIVO"
    elif l == "NO":
        return "NEGATIVO"
    elif j == "INVALIDO":
        return "INVALIDO"
    elif j == "NO":
        return "NO HUBO CONTACTO"
    elif j == "SI":
        return "FALTA POSTURA"
    return ""

df['RESULTADO'] = df.apply(calcular_resultado, axis=1)

# === DETECTAR ERRORES LÓGICOS ===
for i, row in df.iterrows():
    j = row.get('¿SE COMUNICÓ?', '')
    l = row.get('¿APOYA?', '')
    if j == "NO" and l == "SI":
        errores_logicos.append(f"Fila {i+2}: NO CONTACTADO pero APOYA SI")
    elif j == "INVALIDO" and l == "SI":
        errores_logicos.append(f"Fila {i+2}: INVALIDO pero APOYA SI")

# === GUARDAR EN BASE DE DATOS ===
df.to_sql('datos_limpios', con=engine, if_exists='replace', index=False)
print("✅ Tabla 'datos_limpios' actualizada en MariaDB")

# === GENERAR RESUMEN PIVOT ===
if 'FECHA LLAMADO' not in df.columns or 'OPERADOR' not in df.columns:
    raise ValueError("Faltan las columnas 'FECHA LLAMADO' u 'OPERADOR' necesarias para el resumen.")

conteo = df.groupby(['FECHA LLAMADO', 'OPERADOR', 'RESULTADO']).size().reset_index(name='CANTIDAD')
pivot = conteo.pivot_table(index=['FECHA LLAMADO', 'OPERADOR'], columns='RESULTADO', values='CANTIDAD', fill_value=0)
pivot['TOTAL'] = pivot.sum(axis=1)
pivot.reset_index(inplace=True)

# === GUARDAR RESUMEN COMO EXCEL LOCAL ===
os.makedirs("outputs/resumen_diario", exist_ok=True)
fecha_actual = datetime.now().strftime("%Y-%m-%d")
archivo_salida = f"outputs/resumen_diario/resumen_automatico_{fecha_actual}.xlsx"
pivot.to_excel(archivo_salida, index=False, engine='openpyxl')

print(f"📁 Resumen generado en: {archivo_salida}")

# === MOSTRAR ERRORES LÓGICOS ===
if errores_logicos:
    print("\n⚠️ Errores lógicos detectados:")
    for err in errores_logicos:
        print("-", err)
else:
    print("✅ Sin errores lógicos detectados.")

