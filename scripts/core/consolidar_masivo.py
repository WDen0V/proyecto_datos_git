from _env_setup import *  # auto-blindaje
import os
import time
import csv
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
import pandas as pd
from google.api_core import retry
from datetime import datetime

"""
consolidar_masivo.py  –  versión optimizada
-------------------------------------------------
• Consolidación total hacia BASE en 1 escritura.
• Borrado seguro por BLOQUES **en un único batchUpdate** por hoja  ➜  SOLO 1 write/hoja.
• Reintentos exponenciales frente a error 429.
• Log detallado por operador en outputs/consolidacion_log.txt
"""

# === CONFIG ===
SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
ROOT   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CREDS  = Credentials.from_service_account_file(os.path.join(ROOT, "config", "creds.json"), scopes=SCOPES)
gc     = gspread.authorize(CREDS)
service= build('drive',  'v3', credentials=CREDS)
sp_service = build('sheets', 'v4', credentials=CREDS)

CARPETA_OPERADORES_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"
ARCHIVO_BASE_ID       = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
HOJA_BASE             = "BASE"
LOG_PATH              = os.path.join(ROOT, "outputs", "consolidacion_log.txt")

MAPEO = {
    "LOCALIDAD":            "LOCALIDAD",
    "¿APOYA?":              "¿APOYA?",
    "TELÉFONO":             "TELÉFONO",
    "OBSERVACIONES":        "OBSERVACIONES",
    "¿SE ENTABLO CONTACTO?":"¿CONTACTADO?",
    "CANTIDAD":             "CANTIDAD",
    "FECHA LLAMADO":        "ÚLTIMA FECHA"
}
C_DNI  = "DNI"
C_OP   = "ASIGNADO A"

# ========== helpers ==========
@retry.Retry(predicate=retry.if_exception_type(gspread.exceptions.APIError), initial=4, maximum=64, deadline=300)
def safe_batch_update(spreadsheet_id, body):
    """Wrapper con reintento exponencial para evita 429."""
    sp_service.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id, body=body).execute()


def obtener_archivos():
    r = service.files().list(q=f"'{CARPETA_OPERADORES_ID}' in parents and mimeType='application/vnd.google-apps.spreadsheet' and trashed = false", fields="files(id, name)").execute()
    return r.get("files", [])


def agrupar(indices):
    """Agrupa índices consecutivos en tuplas (ini, fin) 1‑based, fin INCLUSIVO."""
    if not indices:
        return []
    blocs = []
    s = e = indices[0]
    for i in indices[1:]:
        if i == e+1:
            e = i
        else:
            blocs.append((s, e))
            s = e = i
    blocs.append((s, e))
    return blocs

# ========== main ==========

def main():
    wb_base = gc.open_by_key(ARCHIVO_BASE_ID)
    ws_base = wb_base.worksheet(HOJA_BASE)
    datos   = ws_base.get_all_values()
    df_base = pd.DataFrame(datos[1:], columns=datos[0])
    df_base[C_DNI] = df_base[C_DNI].astype(str).str.strip()

    log_lines = []
    files = obtener_archivos()

    for f in files:
        if not f['name'].startswith("OPERADOR_"):
            continue
        operador = f['name'].replace("OPERADOR_", "").strip()
        ss_op   = gc.open_by_key(f['id'])
        ws_op   = ss_op.get_worksheet(0)
        sheet_id= ws_op._properties['sheetId']
        df_op   = pd.DataFrame(ws_op.get_all_records())
        if df_op.empty:
            continue
        df_op[C_DNI] = df_op[C_DNI].astype(str).str.strip()

        filas_borrar = []
        act_count    = 0

        for idx, row in df_op.iterrows():
            if not str(row.get("¿SE ENTABLO CONTACTO?", "")).strip():
                continue
            dni = str(row.get(C_DNI, "")).strip()
            if not dni:
                continue
            b_idx = df_base[df_base[C_DNI] == dni].index
            if b_idx.empty:
                continue
            b = b_idx[0]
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
                filas_borrar.append(idx + 2)  # 1‑based + header
                act_count += 1

        # ----- borrar bloques contiguos en un solo batchUpdate -----
        bloques = agrupar(sorted(filas_borrar))
        if bloques:
            requests = [{
                "deleteDimension": {
                    "range": {
                        "sheetId": sheet_id,
                        "dimension": "ROWS",
                        "startIndex": ini-1,
                        "endIndex": fin     # endIndex es EXCLUSIVO
                    }
                }
            } for ini, fin in bloques]
            safe_batch_update(ss_op.id, {"requests": requests})

        log_lines += [f"OPERADOR {operador}",
                      f"- filas procesadas: {len(filas_borrar)}",
                      f"- actualizaciones: {act_count}",
                      "----------------------------------------"]

    # ----- actualizar BASE de una sola vez -----
    ws_base.clear()
    ws_base.update([df_base.columns.tolist()] + df_base.values.tolist())

    # ----- log -----
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write(f"Consolidación ejecutada: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("\n".join(log_lines))

    print("✅ Consolidación masiva terminada. Log en outputs/consolidacion_log.txt")


if __name__ == "__main__":
    main()
