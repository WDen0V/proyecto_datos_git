#!/usr/bin/env python3
# consolidar_masivo.py
# ──────────────────────────────────────────────────────────────────────────────
# • Consolidación total hacia BASE en 1 escritura.
# • Borrado seguro por BLOQUES con **una sola batchUpdate** por hoja.
# • Reintentos exponenciales frente a error 429.
# • Ajuste de índices al número real de filas **y** borrado descendente
#   (de abajo hacia arriba) para que los índices no se desplacen.
# • Log detallado por operador en outputs/consolidacion_log.txt
# ──────────────────────────────────────────────────────────────────────────────

from _env_setup import *  # auto-blindaje
import os
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
import pandas as pd
from google.api_core import retry
from datetime import datetime

# === CONFIG ===
SCOPES   = ["https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"]
ROOT     = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CREDS    = Credentials.from_service_account_file(
              os.path.join(ROOT, "config", "creds.json"), scopes=SCOPES)
gc       = gspread.authorize(CREDS)
drive    = build('drive',   'v3', credentials=CREDS)
sheets   = build('sheets',  'v4', credentials=CREDS)

CARPETA_OPERADORES_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"
ARCHIVO_BASE_ID       = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
HOJA_BASE             = "BASE"
LOG_PATH              = os.path.join(ROOT, "outputs", "consolidacion_log.txt")

MAPEO = {
    "LOCALIDAD":             "LOCALIDAD",
    "¿APOYA?":               "¿APOYA?",
    "TELÉFONO":              "TELÉFONO",
    "OBSERVACIONES":         "OBSERVACIONES",
    "¿SE ENTABLO CONTACTO?": "¿CONTACTADO?",
    "CANTIDAD":              "CANTIDAD",
    "FECHA LLAMADO":         "ÚLTIMA FECHA"
}
C_DNI = "DNI"
C_OP  = "ASIGNADO A"


# === HELPERS ===
@retry.Retry(predicate=retry.if_exception_type(gspread.exceptions.APIError),
             initial=4, maximum=64, deadline=300)
def safe_batch_update(spreadsheet_id: str, body: dict):
    """Ejecuta batchUpdate con reintento exponencial."""
    sheets.spreadsheets().batchUpdate(
        spreadsheetId=spreadsheet_id, body=body
    ).execute()


def obtener_archivos_operadores():
    """Devuelve lista de {id, name} de spreadsheets de la carpeta de operadores."""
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
    """Agrupa índices consecutivos → [(ini, fin)]  (1-based, fin INCLUSIVO)."""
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


# === MAIN ===
def main():
    # ── Cargar BASE
    ws_base = gc.open_by_key(ARCHIVO_BASE_ID).worksheet(HOJA_BASE)
    datos   = ws_base.get_all_values()
    df_base = pd.DataFrame(datos[1:], columns=datos[0])
    df_base[C_DNI] = df_base[C_DNI].astype(str).str.strip()

    log_lines = []

    # ── Iterar archivos de operadores
    for archivo in obtener_archivos_operadores():
        if not archivo['name'].startswith("OPERADOR_"):
            continue

        operador = archivo['name'].replace("OPERADOR_", "").strip()
        ss_op    = gc.open_by_key(archivo['id'])
        ws_op    = ss_op.get_worksheet(0)
        sheet_id = ws_op._properties['sheetId']

        valores = ws_op.get_all_values()
        if len(valores) < 2:          # Sólo cabecera
            continue

        df_op = pd.DataFrame(valores[1:], columns=valores[0])
        df_op[C_DNI] = df_op[C_DNI].astype(str).str.strip()

        filas_borrar, act_count = [], 0

        # ── Actualizar BASE con filas del operador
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
                filas_borrar.append(idx + 2)      # 1-based en la hoja
                act_count += 1

        # ── Preparar bloques de borrado
        max_row = len(valores)                    # filas reales leídas
        bloques = [
            (ini, min(fin, max_row))
            for ini, fin in agrupar(sorted(filas_borrar))
            if ini <= max_row
        ]
        # Borrar de ABAJO → ARRIBA para que los índices no se desplacen
        bloques.sort(key=lambda x: x[0], reverse=True)

        if bloques:
            requests = [{
                "deleteDimension": {
                    "range": {
                        "sheetId": sheet_id,
                        "dimension": "ROWS",
                        "startIndex": ini - 1,    # 0-based
                        "endIndex":   fin         # exclusivo
                    }
                }
            } for ini, fin in bloques]
            safe_batch_update(ss_op.id, {"requests": requests})

        # ── Log por operador
        log_lines.extend([
            f"OPERADOR {operador}",
            f"- filas procesadas: {len(filas_borrar)}",
            f"- actualizaciones: {act_count}",
            "----------------------------------------"
        ])

    # ── Volcar BASE de una sola vez
    ws_base.clear()
    ws_base.update([df_base.columns.tolist()] + df_base.values.tolist())

    # ── Guardar log
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "w", encoding="utf-8") as fh:
        fh.write(f"Consolidación ejecutada: {datetime.now():%Y-%m-%d %H:%M:%S}\n\n")
        fh.write("\n".join(log_lines))

    print("✅ Consolidación masiva terminada. Log en outputs/consolidacion_log.txt")


if __name__ == "__main__":
    main()

