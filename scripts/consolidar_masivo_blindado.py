#!/usr/bin/env python3
# consolidar_masivo_blindado.py

from _env_setup import *  # auto-blindaje
import os
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
import pandas as pd
from google.api_core import retry
from datetime import datetime
import time

# === CONFIG ===
SCOPES = ["https://www.googleapis.com/auth/spreadsheets",
          "https://www.googleapis.com/auth/drive"]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CREDS = Credentials.from_service_account_file(
    os.path.join(ROOT, "config", "creds.json"), scopes=SCOPES)
gc = gspread.authorize(CREDS)
drive = build('drive', 'v3', credentials=CREDS)
sheets = build('sheets', 'v4', credentials=CREDS)

CARPETA_OPERADORES_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"
ARCHIVO_BASE_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
HOJA_BASE = "BASE"
LOG_PATH = os.path.join(ROOT, "outputs", "consolidacion_log.txt")

ENCABEZADO_ESPERADO = ["NOMBRE", "DNI", "TELÉFONO", "LOCALIDAD", 
                       "¿SE ENTABLO CONTACTO?", "¿APOYA?", 
                       "OBSERVACIONES", "FECHA LLAMADO", "CANTIDAD"]

MAPEO = {
    "LOCALIDAD": "LOCALIDAD",
    "¿APOYA?": "¿APOYA?",
    "TELÉFONO": "TELÉFONO",
    "OBSERVACIONES": "OBSERVACIONES",
    "¿SE ENTABLO CONTACTO?": "¿CONTACTADO?",
    "CANTIDAD": "CANTIDAD",
    "FECHA LLAMADO": "ÚLTIMA FECHA"
}
C_DNI = "DNI"
C_OP = "ASIGNADO A"
MAX_RETRIES = 5

@retry.Retry(predicate=retry.if_exception_type(gspread.exceptions.APIError),
             initial=4, maximum=64, deadline=300)
def safe_batch_update(spreadsheet_id: str, body: dict):
    sheets.spreadsheets().batchUpdate(
        spreadsheetId=spreadsheet_id, body=body
    ).execute()

def safe_update(ws, rango, valores):
    for intento in range(MAX_RETRIES):
        try:
            ws.update(rango, valores)
            return True
        except Exception as e:
            print(f"⚠️ Intento {intento+1} falló al actualizar {rango}: {e}")
            time.sleep(2 ** intento)
    print(f"❌ Fallo definitivo al actualizar {rango}. Saltando.")
    return False

def obtener_archivos_operadores():
    res = drive.files().list(
        q=(
            f"'{CARPETA_OPERADORES_ID}' in parents and "
            "mimeType='application/vnd.google-apps.spreadsheet' and "
            "trashed=false"
        ),
        fields="files(id, name)"
    ).execute()
    return res.get("files", [])

def agrupar(indices):
    if not indices:
        return []
    bloques, ini, fin = [], indices[0], indices[0]
    for i in indices[1:]:
        if i == fin + 1:
            fin = i
        else:
            bloques.append((ini, fin))
            ini = fin = i
    bloques.append((ini, fin))
    return bloques

def main():
    ws_base = gc.open_by_key(ARCHIVO_BASE_ID).worksheet(HOJA_BASE)
    datos = ws_base.get_all_values()
    df_base = pd.DataFrame(datos[1:], columns=datos[0])
    df_base[C_DNI] = df_base[C_DNI].astype(str).str.strip()
    df_base["_modificada"] = False

    log_lines = []

    for archivo in obtener_archivos_operadores():
        if not archivo['name'].startswith("OPERADOR_"):
            continue

        operador = archivo['name'].replace("OPERADOR_", "").strip()
        ss_op = gc.open_by_key(archivo['id'])
        ws_op = ss_op.get_worksheet(0)
        sheet_id = ws_op._properties['sheetId']

        valores = ws_op.get("A1:I")
        if len(valores) < 2:
            continue

        cabecera = valores[0]
        if cabecera != ENCABEZADO_ESPERADO:
            print(f"❌ ERROR: Encabezado incorrecto en hoja '{archivo['name']}'")
            print(f"→ Esperado: {ENCABEZADO_ESPERADO}")
            print(f"→ Encontrado: {cabecera}")
            print("🛑 Se cancela la ejecución para proteger los datos.")
            return

        filas_validas, errores = [], []
        for idx, fila in enumerate(valores[1:], start=2):
            if len(fila) != len(cabecera):
                errores.append(f"Fila {idx} → {len(fila)} columnas")
            else:
                filas_validas.append(fila)

        if errores:
            print(f"⚠️ Filas defectuosas encontradas en hoja '{archivo['name']}':")
            for err in errores:
                print(" -", err)

        df_op = pd.DataFrame(filas_validas, columns=cabecera)
        df_op[C_DNI] = df_op[C_DNI].astype(str).str.strip()

        filas_borrar, act_count, dnis_a_borrar = [], 0, []

        for idx, row in df_op.iterrows():
            if not str(row.get("¿SE ENTABLO CONTACTO?", "")).strip():
                continue
            dni = row.get(C_DNI, "").strip()
            if not dni:
                continue

            match = df_base[df_base[C_DNI] == dni]
            if match.empty:
                continue

            b = match.index[0]
            changed = False
            for col_o, col_b in MAPEO.items():
                nuevo = str(row.get(col_o, "")).strip()
                if nuevo and nuevo != str(df_base.at[b, col_b]).strip():
                    df_base.at[b, col_b] = nuevo
                    changed = True
            if changed or not df_base.at[b, C_OP]:
                df_base.at[b, C_OP] = operador
                changed = True
            if changed:
                df_base.at[b, "_modificada"] = True
                filas_borrar.append(idx + 2)
                dnis_a_borrar.append(dni)
                act_count += 1

        if filas_borrar:
            print(f"📄 Hoja {archivo['name']}: se borrarían {len(filas_borrar)} filas.")
            print("DNI a borrar:", dnis_a_borrar)
            confirm = input("¿Confirmar borrado? (s/n): ").strip().lower()
            if confirm == "s":
                bloques = agrupar(sorted(filas_borrar))
                bloques.sort(key=lambda x: x[0], reverse=True)
                requests = [{
                    "deleteDimension": {
                        "range": {
                            "sheetId": sheet_id,
                            "dimension": "ROWS",
                            "startIndex": ini - 1,
                            "endIndex": fin
                        }
                    }
                } for ini, fin in bloques]
                safe_batch_update(ss_op.id, {"requests": requests})
            else:
                print("⏩ Borrado cancelado por el usuario.")

        log_lines.extend([
            f"OPERADOR {operador}",
            f"- filas procesadas: {len(filas_borrar)}",
            f"- actualizaciones: {act_count}",
            "----------------------------------------"
        ])

    modificadas_idx = df_base[df_base["_modificada"]].index.tolist()
    if not modificadas_idx:
        print("⚠️ No hubo modificaciones en BASE. Nada que actualizar.")
    else:
        bloques = agrupar(modificadas_idx)
        for ini, fin in bloques:
            rango = f"A{ini+2}:S{fin+2}"
            valores = df_base.iloc[ini:fin+1, :19].values.tolist()
            safe_update(ws_base, rango, valores)
            time.sleep(2)

    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "w", encoding="utf-8") as fh:
        fh.write(f"Consolidación ejecutada: {datetime.now():%Y-%m-%d %H:%M:%S}\n\n")
        fh.write("\n".join(log_lines))
        fh.write("\n\nDNIs actualizados:\n")
        for dni in df_base.loc[df_base["_modificada"], C_DNI]:
            fh.write(f"- {dni}\n")

    print("✅ Consolidación masiva terminada. Log en outputs/consolidacion_log.txt")

if __name__ == "__main__":
    main()
