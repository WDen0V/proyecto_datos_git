#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje
# -*- coding: utf-8 -*-
# consolidar_operadores.py  (versión con update masivo A-H y sincronización incremental de BASE, corregido values_batch_update)

# ---------- CONFIG ----------
FOLDER_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"
PILOTO_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
CSV_PATH  = "../data/base_A.csv"
DB_PATH   = "../db/datos_local.db"
LOG_DIR   = "../logs"
MAP       = {0:0,1:1,2:4,3:6,4:9,5:11,6:18,7:14,8:12}
K_INDEX   = 10
# -----------------------------

import os, re, time, itertools, sqlite3
from datetime import datetime
import pandas as pd
import gspread
from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials
from utils import conectar_gspread

# ---- Normalización de texto ----
TILDES = str.maketrans("ÁÉÍÓÚÜÑáéíóúüñ", "AEIOUUNaeiouun")
def sin_tildes(t): return (t or "").translate(TILDES)
def mayus(t):    return sin_tildes(t).strip().upper()
def title_case(t): return " ".join(sin_tildes(t).split()).title()
def solo_dig(t):  return re.sub(r"\D", "", t or "")
def limpiar_dni(t): return solo_dig(t)
def normalizar_fecha(t):
    t = (t or "").strip()
    for fmt in ("%d/%m/%Y","%d-%m-%Y","%Y-%m-%d"):  
        try: return datetime.strptime(t, fmt).strftime("%d/%m/%Y")
        except ValueError: pass
    return t

# Genera rangos consecutivos (1-based indices)
def rangos_consecutivos_1b(filas):
    filas.sort()
    for _, grupo in itertools.groupby(enumerate(filas), lambda x: x[0] - x[1]):
        seq = [x[1] for x in grupo]
        yield seq[0], seq[-1]

# Retry para batch_update de Google Sheets
def batch_retry(spreadsheet, requests, retries=5, delay=3):
    for i in range(retries):
        try:
            spreadsheet.batch_update({"requests": requests})
            return True
        except gspread.exceptions.APIError as e:
            if "429" in str(e):
                time.sleep(delay); delay *= 2
            else:
                raise
    return False

# Función principal
def consolidar():
    os.makedirs(LOG_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log = []

    # Conexión a Sheets y Drive
    gc = conectar_gspread()
    creds_drive = getattr(gc, "auth", None) or Credentials.from_service_account_file(
        "../config/creds.json",
        scopes=[
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]
    )
    drive = build("drive", "v3", credentials=creds_drive)

    # Listar hojas OPERADOR_
    q = f"'{FOLDER_ID}' in parents and mimeType='application/vnd.google-apps.spreadsheet'"
    q += " and trashed=false and name contains 'OPERADOR_'"
    operadores = drive.files().list(q=q, fields="files(id,name)").execute().get("files", [])
    if not operadores:
        print("❗ Sin hojas OPERADOR_"); return

    # Leer BASE
    sh_base = gc.open_by_key(PILOTO_ID)
    ws_base = sh_base.worksheet("BASE")
    all_base = ws_base.get_all_values()
    header, cuerpo = all_base[0], all_base[1:]
    dni2fila = {limpiar_dni(r[1]): idx+2 for idx, r in enumerate(cuerpo)}

    filas_modificar = []

    # Procesar cada operador
    for f in operadores:
        ws = gc.open_by_key(f["id"]).sheet1
        datos = ws.get_all_values()
        if len(datos) <= 1: continue
        operador = f["name"].replace("OPERADOR_", "")

        filas_borrar, incong_cells, filas_ok = [], [], []

        # Normalizar columnas A-H
        norm = []
        for row in datos[1:]:
            row += [""] * 9
            norm.append([
                title_case(row[0]), limpiar_dni(row[1]), solo_dig(row[2]),
                mayus(row[3]), mayus(row[4]), mayus(row[5]),
                row[6].strip(), normalizar_fecha(row[7])
            ])
        ws.update(values=norm, range_name=f"A2:H{len(norm)+1}", value_input_option="USER_ENTERED")

        # Consolidar y marcar incongruencias
        for idx, row in enumerate(datos[1:], start=2):
            row += [""] * 9
            E, F = mayus(row[4]), mayus(row[5])
            dni = limpiar_dni(row[1])
            if not (E or F): continue
            if (E == "SI" and not F) or (E in {"NO", "INVALIDO"} and F):
                incong_cells.append({"range": f"J{idx}", "values": [["INCONG"]]}); continue
            base_fila = dni2fila.get(dni)
            if not base_fila:
                log.append(f"{f['name']} fila {idx}: DNI {dni} no hallado"); continue
            base_row = cuerpo[base_fila - 2]
            for o, d in MAP.items():
                if len(base_row) <= d: base_row.extend([""] * (d - len(base_row) + 1))
                base_row[d] = row[o]
            if len(base_row) <= K_INDEX: base_row.extend([""] * (K_INDEX - len(base_row) + 1))
            base_row[K_INDEX] = operador

            filas_borrar.append(idx)
            filas_ok.append(f"fila {idx} DNI {dni}")
            filas_modificar.append(base_fila)

        if incong_cells:
            ws.batch_update(incong_cells, value_input_option="RAW")

        # Borrado robusto de filas en bloques
        if filas_borrar:
            filas = sorted(set(filas_borrar))
            current = ws.row_count
            valid = [r for r in filas if r <= current]
            bloques = list(rangos_consecutivos_1b(valid))
            for start, end in sorted(bloques, key=lambda x: x[0], reverse=True):
                if end > current: end = current
                req = [{
                    "deleteDimension": {
                        "range": {
                            "sheetId": ws.id,
                            "dimension": "ROWS",
                            "startIndex": start - 1,
                            "endIndex": end
                        }
                    }
                }]
                batch_retry(ws.spreadsheet, req)
                current -= (end - start + 1)
            removed = sum(e - s + 1 for s, e in bloques)
            omitted = set(filas) - set(valid)
            log.append(f"{f['name']}: eliminadas {removed} filas en {len(bloques)} bloques")
            if omitted:
                log.append(f"{f['name']}: filas omitidas (fuera de rango): {sorted(omitted)}")

        if filas_ok:
            log.extend([f"✔ {f['name']} → {x}" for x in filas_ok])

    # Sincronización incremental de BASE
    if filas_modificar:
        mods = sorted(set(filas_modificar))
        # Columna final
        def col_letter(i):
            s = ""
            while i:
                i, rem = divmod(i - 1, 26)
                s = chr(65 + rem) + s
            return s
        last_col = col_letter(len(header))
        bloques = list(rangos_consecutivos_1b(mods))
        data = []
        for s, e in bloques:
            a1 = f"A{s}:{last_col}{e}"
            data.append({"range": a1, "values": cuerpo[s - 2:e - 1]})
        body = {"valueInputOption": "USER_ENTERED", "data": data}
        sh_base.values_batch_update(body)
        log.append(f"BASE: actualizadas {len(mods)} filas en {len(bloques)} bloques")
    else:
        log.append("BASE: no hubo cambios que sincronizar")

    # Guardar CSV y SQLite local
    df = pd.DataFrame(cuerpo, columns=header)
    df.to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    conn = sqlite3.connect(DB_PATH)
    df.to_sql("base_a", conn, if_exists="replace", index=False)
    conn.close()

    # Escritura de log
    lp = os.path.join(LOG_DIR, f"consolidar_operadores_{ts}.txt")
    with open(lp, "w", encoding="utf-8") as f:
        f.write("\n".join(log))
    print(f"📄 Log guardado en {lp}\nFin consolidación.")

if __name__ == "__main__":
    consolidar()
