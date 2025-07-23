import pandas as pd
import unicodedata
from datetime import datetime

# === Rutas ===
ruta_csv = '/home/hiddenroute/Escritorio/data/base_A.csv'
ahora = datetime.now().strftime('%Y-%m-%d_%H%M')
ruta_excel = f'/home/hiddenroute/Escritorio/data/resumen_diario_{ahora}.xlsx'

# === Funciones auxiliares ===
def normalizar_texto(val):
    if not isinstance(val, str):
        val = str(val)
    val = val.strip().upper()
    val = unicodedata.normalize("NFD", val).encode("ascii", "ignore").decode("utf-8")
    return val

def consolidar_postura(fila):
    val_j = fila.get("¿CONTACTADO?", "").strip().upper()
    val_l = fila.get("¿APOYA?", "").strip().upper()

    if val_l == "SI":
        return "POSITIVO"
    elif val_l == "NO":
        return "NEGATIVO"
    else:
        if val_j == "INVALIDO":
            return "INVALIDO"
        elif val_j == "NO":
            return "NO HUBO CONTACTO"
        elif val_j == "SI":
            return "FALTA POSTURA"
        else:
            return ""

def validar_errores(fila):
    contacto = fila.get("¿CONTACTADO?", "").strip().upper()
    apoya = fila.get("¿APOYA?", "").strip().upper()
    if contacto == "NO" and apoya == "SI":
        return "NO CONTACTADO pero APOYA SI"
    elif contacto == "INVALIDO" and apoya == "SI":
        return "INVALIDO pero APOYA SI"
    return ""

# === 1. Cargar CSV ===
df = pd.read_csv(ruta_csv, low_memory=False).fillna("")

# === 2. Normalizar columnas relevantes ===
for col in ["¿CONTACTADO?", "ASIGNADO A", "¿APOYA?"]:
    if col in df.columns:
        df[col] = df[col].apply(normalizar_texto)

# === 3. Calcular columna P (Resultado Consolidado) ===
df["Resultado Consolidado"] = df.apply(consolidar_postura, axis=1)

# === 4. Validar errores lógicos ===
df["ERROR LOGICO"] = df.apply(validar_errores, axis=1)
df_errores = df[df["ERROR LOGICO"] != ""]

# === 5. Crear tabla dinámica (pivot) ===
if "ÚLTIMA FECHA" in df.columns and "ASIGNADO A" in df.columns:
    pivot = df.pivot_table(
        index=["ÚLTIMA FECHA", "ASIGNADO A"],
        columns="Resultado Consolidado",
        aggfunc='size',
        fill_value=0
    ).reset_index()
    pivot = pivot.sort_values(by=["ÚLTIMA FECHA", "ASIGNADO A"])
else:
    print("⚠️ No se encontraron columnas 'ÚLTIMA FECHA' o 'ASIGNADO A'. No se puede generar resumen.")
    pivot = pd.DataFrame()

# === 6. Guardar en Excel ===
with pd.ExcelWriter(ruta_excel, engine='openpyxl') as writer:
    if not pivot.empty:
        pivot.to_excel(writer, sheet_name='RESUMEN', index=False)
    if not df_errores.empty:
        columnas_errores = ["DNI", "Nombre y Apellido", "ERROR LOGICO"]
        columnas_presentes = [col for col in columnas_errores if col in df_errores.columns]
        df_errores[columnas_presentes].to_excel(writer, sheet_name='ERRORES', index=False)

print(f"✅ Archivo generado: {ruta_excel}")

