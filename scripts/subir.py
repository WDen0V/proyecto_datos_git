from _env_setup import *  # auto-blindaje
import pandas as pd
from utils import conectar_gspread

BAUX_ID = "1Bw_aZtNDozGD9iRYzhTyg6_5rSLDBUk4Ahp5tq_lug0"
HOJA_OBJETIVO = "FORMSSSSS"
CSV_PATH = "../data/base_BAUX.csv"

# Columnas en la hoja destino
columnas_formssss = [
    "Apellido y Nombre",
    "Documento",
    "CELULAR",
    "LOCALIDAD",
    "POSTURA",
    "FORMS",
    "OBSERVACIONES",
    "DIRECCIÓN",
    "ASIGNADO A"
]

# Mapeo desde base_BAUX.csv
mapeo_columnas = {
    "Apellido y Nombre": "Nombre y Apellido",
    "Documento": "DNI",
    "CELULAR": "TELÉFONO",
    "LOCALIDAD": "LOCALIDAD",
    "POSTURA": "¿APOYA?",
    "OBSERVACIONES": "OBSERVACIONES",
    "DIRECCIÓN": "DIRECCIÓN",
    "ASIGNADO A": "ASIGNADO A"
    # FORMS se deja vacío
}

def subir_registro_piloto():
    df = pd.read_csv(CSV_PATH).head(1).fillna("")
    fila_original = df.iloc[0]
    dni_a_subir = str(fila_original.get("DNI", "")).strip()

    if not dni_a_subir:
        print("❌ No se encontró un DNI válido en la fila. Abortando.")
        return

    # Conectar y leer DNIs existentes
    cliente = conectar_gspread()
    hoja = cliente.open_by_key(BAUX_ID).worksheet(HOJA_OBJETIVO)
    dni_existentes = hoja.col_values(2)[1:]  # Columna 2 = Documento, saltar encabezado
    dni_existentes = [d.strip() for d in dni_existentes if d.strip()]

    if dni_a_subir in dni_existentes:
        print(f"⚠️ El DNI {dni_a_subir} ya está presente en la hoja. No se sube nada.")
        return

    # Construir fila final alineada
    fila_final = []
    for col_destino in columnas_formssss:
        if col_destino == "FORMS":
            fila_final.append("")
        else:
            col_origen = mapeo_columnas.get(col_destino, "")
            valor = fila_original.get(col_origen, "")
            fila_final.append(str(valor))

    # Mostrar la fila antes de subir
    print("📤 Fila que se va a subir:")
    for i, valor in enumerate(fila_final, start=1):
        print(f"{i:02d}. {columnas_formssss[i-1]} → {valor}")

    hoja.append_row(fila_final, value_input_option="USER_ENTERED")
    print(f"✅ Registro con DNI {dni_a_subir} subido correctamente y en orden.")

if __name__ == "__main__":
    subir_registro_piloto()
