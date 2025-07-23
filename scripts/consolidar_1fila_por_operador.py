from _env_setup import *  # auto-blindaje
import os
import csv
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
import pandas as pd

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
COLUMNA_OPERADOR = "ASIGNADO A"

MAPEO = {
    "LOCALIDAD": "LOCALIDAD",
    "¿APOYA?": "¿APOYA?",
    "TELÉFONO": "TELÉFONO",
    "OBSERVACIONES": "OBSERVACIONES",
    "¿SE ENTABLO CONTACTO?": "¿CONTACTADO?",
    "CANTIDAD": "CANTIDAD",
    "FECHA LLAMADO": "ÚLTIMA FECHA"
}

# === FUNCIONES ===
def obtener_archivos_de_carpeta(carpeta_id):
    resultados = service.files().list(
        q=f"'{carpeta_id}' in parents and mimeType='application/vnd.google-apps.spreadsheet' and trashed = false",
        fields="files(id, name)"
    ).execute()
    return resultados.get("files", [])

def leer_hoja_como_df(ws):
    datos = ws.get_all_records()
    return pd.DataFrame(datos)

def main():
    wb_base = gc.open_by_key(ARCHIVO_BASE_ID)
    ws_base = wb_base.worksheet(HOJA_BASE)
    data_base = ws_base.get_all_values()
    headers = data_base[0]
    df_base = pd.DataFrame(data_base[1:], columns=headers)
    df_base[COLUMNA_DNI] = df_base[COLUMNA_DNI].astype(str).str.strip()

    archivos = obtener_archivos_de_carpeta(CARPETA_OPERADORES_ID)
    resumen = []

    for archivo in archivos:
        nombre = archivo["name"]
        if not nombre.startswith("OPERADOR_"):
            continue
        operador = nombre.replace("OPERADOR_", "").strip()
        ss_op = gc.open_by_key(archivo["id"])
        ws_op = ss_op.get_worksheet(0)
        df_op = leer_hoja_como_df(ws_op)

        if COLUMNA_DNI not in df_op.columns or "¿SE ENTABLO CONTACTO?" not in df_op.columns:
            continue
        df_op[COLUMNA_DNI] = df_op[COLUMNA_DNI].astype(str).str.strip()

        for idx, fila in df_op.iterrows():
            if not fila.get("¿SE ENTABLO CONTACTO?", "").strip():
                continue

            dni = fila.get(COLUMNA_DNI, "").strip()
            if not dni:
                continue

            match_idx = df_base[df_base[COLUMNA_DNI] == dni].index
            if not match_idx.empty:
                i = match_idx[0]
                cambios = {"DNI": dni, "Operador": operador}
                for col_op, col_base in MAPEO.items():
                    nuevo = str(fila.get(col_op, "")).strip()
                    if nuevo:
                        df_base.at[i, col_base] = nuevo
                        cambios[col_base] = nuevo
                df_base.at[i, COLUMNA_OPERADOR] = operador
                cambios[COLUMNA_OPERADOR] = operador

                # Eliminar la fila del operador
                ws_op.delete_rows(idx + 2)  # +2 por encabezado y base-1
                resumen.append(cambios)
                break  # Solo una fila por operador

    # Subir cambios a Google Sheets
    ws_base.clear()
    ws_base.update([headers] + df_base.values.tolist(), value_input_option="USER_ENTERED")

    # Guardar CSV de resumen
    output_path = os.path.join(ROOT, "outputs", "consolidacion_resumen.csv")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=resumen[0].keys())
        writer.writeheader()
        writer.writerows(resumen)

if __name__ == "__main__":
    main()
