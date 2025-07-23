#!/usr/bin/env python3
# consolidar_masivo_blindado_observaciones.py

from _env_setup import *
import os
import gspread
from gspread.exceptions import APIError
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
import pandas as pd
from google.api_core import retry
from datetime import datetime
import time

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
                       "OBSERVACIONES", "FECHA LLAMADO", "CANTIDAD",
                       "TRASLADO", "DOMICILIO"]  # Nuevas columnas agregadas
VALORES_VALIDOS_CONTACTO = ["SÍ", "SI", "NO", "INVÁLIDO", "INVALIDO",
                            "NO CONTESTA", "BUZÓN", "BUZON", "NO RESPONDE"]
MAPEO = {
    "LOCALIDAD": "LOCALIDAD",
    "¿APOYA?": "¿APOYA?",
    "TELÉFONO": "TELÉFONO",
    "OBSERVACIONES": "OBSERVACIONES",
    "¿SE ENTABLO CONTACTO?": "¿CONTACTADO?",
    "CANTIDAD": "CANTIDAD",
    "FECHA LLAMADO": "ÚLTIMA FECHA",
    "TRASLADO": "TRASLADO",      # Nueva columna mapeada
    "DOMICILIO": "DIRECCIÓN"     # Nueva columna mapeada
}
C_DNI = "DNI"
C_OP = "ASIGNADO A"

@retry.Retry(predicate=retry.if_exception_type(gspread.exceptions.APIError),
             initial=4, maximum=64, deadline=300)
def safe_batch_update(spreadsheet_id: str, body: dict):
    sheets.spreadsheets().batchUpdate(
        spreadsheetId=spreadsheet_id, body=body).execute()

def safe_update(ws, rango, valores):
    for intento in range(5):
        try:
            ws.update(range_name=rango, values=valores)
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

def fila_trabajada(row):
    contacto = str(row.get("¿SE ENTABLO CONTACTO?", "")).strip()
    obs = str(row.get("OBSERVACIONES", "")).strip()
    return bool(contacto and obs)

def main():
    ws_base = gc.open_by_key(ARCHIVO_BASE_ID).worksheet(HOJA_BASE)
    datos = ws_base.get_all_values()
    df_base = pd.DataFrame(datos[1:], columns=datos[0])
    df_base[C_DNI] = df_base[C_DNI].astype(str).str.strip()
    df_base["_modificada"] = False

    resumen_global = {"procesadas": 0, "actualizadas": 0, "con_error": 0}

    for archivo in obtener_archivos_operadores():
        if not archivo['name'].startswith("OPERADOR_"):
            continue

        operador = archivo['name'].replace("OPERADOR_", "").strip()

        # --- abrir hoja del operador ---------------------------------------
        for intento in range(5):
            try:
                ss_op = gc.open_by_key(archivo['id'])
                break
            except APIError as e:
                print(f"⚠️ No se pudo abrir '{archivo['name']}' (intento {intento+1}): {e}")
                time.sleep(2 ** intento)
        else:
            print(f"❌ No se pudo abrir '{archivo['name']}' después de varios intentos. Abortando.")
            return

        ws_op = ss_op.get_worksheet(0)
        sheet_id = ws_op._properties['sheetId']
        valores = ws_op.get("A1:K")  # Ahora obtenemos 11 columnas debido a las nuevas columnas
        if len(valores) < 2:
            continue

        cabecera = valores[0]
        if cabecera != ENCABEZADO_ESPERADO:
            print(f"❌ Error de encabezado en '{archivo['name']}'. Se omitirá esta hoja.")
            print(f"→ Esperado: {ENCABEZADO_ESPERADO}")
            print(f"→ Encontrado: {cabecera}")
            continue  # Continúa con el siguiente operador

        filas_observaciones = {}
        filas_validas = []

        # --- recorrer filas ------------------------------------------------
        for idx, fila in enumerate(valores[1:], start=2):
            # rellenar vacíos a la derecha
            if len(fila) < len(cabecera):
                fila += [""] * (len(cabecera) - len(fila))
            elif len(fila) > len(cabecera):
                filas_observaciones[idx] = "❌ Fila inválida (estructura: columnas de más)"
                resumen_global["con_error"] += 1
                continue

            row = dict(zip(cabecera, fila))
            if not fila_trabajada(row):
                continue

            valor_contacto = str(row.get("¿SE ENTABLO CONTACTO?", "")).strip().upper()
            if valor_contacto not in VALORES_VALIDOS_CONTACTO:
                filas_observaciones[idx] = "❌ Valor no válido en ¿SE ENTABLO CONTACTO?"
                resumen_global["con_error"] += 1
                continue

            dni = row.get(C_DNI, "").strip()
            if not dni:
                filas_observaciones[idx] = "❌ Falta DNI"
                resumen_global["con_error"] += 1
                continue

            match = df_base[df_base[C_DNI] == dni]
            if match.empty:
                filas_observaciones[idx] = "❌ DNI no encontrado en BASE"
                resumen_global["con_error"] += 1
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
                filas_validas.append(idx)
                resumen_global["actualizadas"] += 1

            resumen_global["procesadas"] += 1

        # --- escribir observaciones en la hoja del operador ----------------
        if filas_observaciones:
            col_obs = len(cabecera)  # columna L (12) en 1-based
            celulas = ws_op.range(2, col_obs + 1, len(valores), col_obs + 1)
            for c in celulas:
                fila_n = c.row
                if fila_n in filas_observaciones:
                    c.value = filas_observaciones[fila_n]
            ws_op.update_cells(celulas, value_input_option="USER_ENTERED")

        # --- borrar filas validadas (confirmación) -------------------------
        if filas_validas:
            print(f"📄 {archivo['name']}: se borrarían {len(filas_validas)} filas válidas.")
            confirm = input("¿Confirmar borrado? (s/n): ").strip().lower()
            if confirm == "s":
                bloques = agrupar(sorted(filas_validas))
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
                safe_batch_update(archivo['id'], {"requests": requests})
            else:
                print("⏩ Borrado cancelado por el usuario.")

    # --- volcar las modificaciones a BASE ---------------------------------
    modificadas_idx = df_base[df_base["_modificada"]].index.tolist()
    if not modificadas_idx:
        print("⚠️ No hubo modificaciones en BASE. Nada que actualizar.")
    else:
        bloques = agrupar(modificadas_idx)
        for ini, fin in bloques:
            rango = f"A{ini+2}:T{fin+2}"  # Ahora son 20 columnas (A-T)
            valores = df_base.iloc[ini:fin+1, :20].values.tolist()
            safe_update(ws_base, rango, valores)
            time.sleep(2)

    # --- escribir LOG -----------------------------------------------------
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "w", encoding="utf-8") as fh:
        fh.write(f"Consolidación ejecutada: {datetime.now():%Y-%m-%d %H:%M:%S}\n\n")
        fh.write(f"Filas procesadas:   {resumen_global['procesadas']}\n")
        fh.write(f"Filas actualizadas: {resumen_global['actualizadas']}\n")
        fh.write(f"Filas con error:    {resumen_global['con_error']}\n\n")
        fh.write("DNIs actualizados:\n")
        for dni in df_base.loc[df_base["_modificada"], C_DNI]:
            fh.write(f"- {dni}\n")

    # --- resumen en consola ----------------------------------------------
    print("\n🔔 RESUMEN GLOBAL")
    print(f"   Procesadas   : {resumen_global['procesadas']}")
    print(f"   Actualizadas : {resumen_global['actualizadas']}")
    print(f"   Con error    : {resumen_global['con_error']}")
    print("✅ Consolidación masiva terminada. Log en outputs/consolidacion_log.txt")

if __name__ == "__main__":
    main()
