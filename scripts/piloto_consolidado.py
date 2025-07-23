from _env_setup import *  # auto-blindaje
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
import pandas as pd
import os

# === CONFIGURACIÓN ===
SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CREDS = Credentials.from_service_account_file(os.path.join(ROOT, "config", "creds.json"), scopes=SCOPES)
gc = gspread.authorize(CREDS)
service = build('drive', 'v3', credentials=CREDS)

# === IDS Y HOJAS ===
CARPETA_OPERADORES_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"
ARCHIVO_BASE_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
HOJA_BASE = "BASE"

# === COLUMNAS ===
COLUMNA_DNI = "DNI"
COLUMNA_OPERADOR = "ASIGNADO A"  # en BASE

# === MAPEOS ===
MAPEO = {
    "LOCALIDAD": "LOCALIDAD",
    "¿APOYA?": "¿APOYA?",
    "TELÉFONO": "TELÉFONO",
    "OBSERVACIONES": "OBSERVACIONES",
    "¿SE ENTABLO CONTACTO?": "¿CONTACTADO?",
    "CANTIDAD": "CANTIDAD"
}

# === FUNCIONES ===

def obtener_archivos_de_carpeta(carpeta_id):
    resultados = service.files().list(
        q=f"'{carpeta_id}' in parents and mimeType='application/vnd.google-apps.spreadsheet' and trashed = false",
        fields="files(id, name)"
    ).execute()
    return resultados.get("files", [])

def leer_hoja_como_df(archivo_id):
    ss = gc.open_by_key(archivo_id)
    ws = ss.get_worksheet(0)
    datos = ws.get_all_records()
    return pd.DataFrame(datos)

def validar_columnas(df, requeridas, nombre_archivo):
    faltantes = [col for col in requeridas if col not in df.columns]
    if faltantes:
        print(f"❌ ERROR en '{nombre_archivo}': faltan columnas {faltantes}")
        return False
    return True

def simular_actualizacion(dni, datos_map, df_base, operador):
    idx = df_base[df_base[COLUMNA_DNI] == dni].index
    if not idx.empty:
        i = idx[0]
        actualizaciones = {}
        for col_op, col_base in MAPEO.items():
            nuevo_valor = datos_map.get(col_op, "")
            actualizaciones[col_base] = {
                "anterior": df_base.at[i, col_base],
                "nuevo": nuevo_valor
            }
        # Agregar nombre de operador en "ASIGNADO A"
        actualizaciones[COLUMNA_OPERADOR] = {
            "anterior": df_base.at[i, COLUMNA_OPERADOR],
            "nuevo": operador
        }
        return i, actualizaciones
    return None, None

def main():
    print("🔍 Descargando hoja BASE...")
    wb_base = gc.open_by_key(ARCHIVO_BASE_ID)
    ws_base = wb_base.worksheet(HOJA_BASE)
    datos_base = ws_base.get_all_values()
    header = datos_base[0]
    df_base = pd.DataFrame(datos_base[1:], columns=header)
    df_base[COLUMNA_DNI] = df_base[COLUMNA_DNI].astype(str).str.strip()

    # Validar columnas en BASE
    columnas_necesarias = list(MAPEO.values()) + [COLUMNA_DNI, COLUMNA_OPERADOR]
    if not validar_columnas(df_base, columnas_necesarias, "BASE"):
        return

    print("📁 Obteniendo archivos de operadores...")
    archivos = obtener_archivos_de_carpeta(CARPETA_OPERADORES_ID)

    resumen_cambios = []

    for archivo in archivos:
        nombre_archivo = archivo['name']
        if not nombre_archivo.startswith("OPERADOR_"):
            continue
        operador = nombre_archivo.replace("OPERADOR_", "").strip()

        print(f"\n📄 Analizando: {nombre_archivo} (Operador: {operador})")
        df_op = leer_hoja_como_df(archivo["id"])

        columnas_requeridas_op = list(MAPEO.keys()) + [COLUMNA_DNI]
        if not validar_columnas(df_op, columnas_requeridas_op, nombre_archivo):
            continue

        df_op[COLUMNA_DNI] = df_op[COLUMNA_DNI].astype(str).str.strip()

        for _, fila in df_op.iterrows():
            dni = str(fila.get(COLUMNA_DNI, "")).strip()
            if not dni:
                continue

            # ⚠️ FILTRO CLAVE: solo si "¿SE ENTABLO CONTACTO?" tiene datos
            if not fila.get("¿SE ENTABLO CONTACTO?", "").strip():
                continue

            datos_map = {col: str(fila.get(col, "")).strip() for col in MAPEO.keys()}
            i, cambios = simular_actualizacion(dni, datos_map, df_base, operador)
            if cambios:
                resumen_cambios.append((dni, cambios))
                print(f"→ Se actualizaría el DNI {dni}:")
                for col, vals in cambios.items():
                    print(f"   Col '{col}': '{vals['anterior']}' → '{vals['nuevo']}'")
            else:
                print(f"✘ No se encontró coincidencia para DNI: {dni}")

    print(f"\n✅ Simulación finalizada. Registros con cambios potenciales: {len(resumen_cambios)}")
    print("⚠️ No se modificó ningún archivo en Drive (modo piloto).")

if __name__ == "__main__":
    main()
