#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/limpiar_operadores.py

— Sin barras de progreso: solo muestra un PORCENTAJE único (0–100%).
— 20% escaneo + 80% procesamiento (Solo BASE: 80% según celdas AUXILIAR limpiadas).
— Detección de columna "AUXILIAR" por encabezado (no hardcodea N).
— Borrado por bloques (deleteDimension) + fallbacks (batchClear / fila-a-fila).
— Reintentos con backoff + jitter y manejo de rate limits (429/5xx).
"""

import os
import sys
import re
import time
import random
import threading
import unicodedata
from datetime import datetime
import tkinter as tk
from tkinter import messagebox, ttk
from concurrent.futures import ThreadPoolExecutor, as_completed

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import gspread
from gspread.exceptions import APIError, GSpreadException

# ── CONFIG ───────────────────────────────────────────────────────────────────────
PILOTO_BASE_ID       = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
PILOTO_SHEET_NAME    = "BASE"
OPERADORES_FOLDER_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"

BASE_DIR   = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CREDS_PATH = os.path.join(BASE_DIR, "config", "creds.json")
LOGS_DIR   = os.path.join(BASE_DIR, "logs")

# Nombre del encabezado a limpiar en Piloto:
COL_LIMPIAR_NAME = "AUXILIAR"
HEADER_ROW = 1  # fila del encabezado

# Columna a comparar (B)
COL_COMPARAR = 2  # B (1-based)

# ── UTILS ────────────────────────────────────────────────────────────────────────
def col_to_letter(n: int) -> str:
    result = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result

def with_retry(fn, *args, retries=5, delay=1.5, backoff=2.0, **kwargs):
    wait = delay
    for attempt in range(1, retries + 1):
        try:
            return fn(*args, **kwargs)
        except (APIError, HttpError, GSpreadException, OSError) as e:
            if attempt == retries:
                raise
            time.sleep(wait * (1 + random.random()*0.25))
            wait *= backoff

def _norm(s: str) -> str:
    if s is None:
        return ""
    s = str(s)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s

def get_col_index_by_header(ws, header_name: str, header_row: int = 1) -> int:
    headers = ws.row_values(header_row)
    target = _norm(header_name)
    for i, h in enumerate(headers, start=1):
        if _norm(h) == target:
            return i
    for i, h in enumerate(headers, start=1):
        if target in _norm(h):
            return i
    raise ValueError(f'No se encontró la columna "{header_name}" en la fila {header_row}. Encabezados: {headers}')

def agrupar_contiguos(filas):
    if not filas:
        return []
    filas = sorted(set(filas))
    bloques, ini = [], filas[0]
    prev = ini
    for x in filas[1:]:
        if x == prev + 1:
            prev = x
        else:
            bloques.append((ini, prev))
            ini = prev = x
    bloques.append((ini, prev))
    return bloques

def _is_rate_limit_error(e: Exception) -> bool:
    if isinstance(e, HttpError):
        code = None
        if getattr(e, "status_code", None):
            code = e.status_code
        elif getattr(e, "resp", None) and getattr(e.resp, "status", None):
            code = int(e.resp.status)
        if code in (429, 500, 502, 503, 504):
            return True
    txt = str(e).lower()
    return any(k in txt for k in ("ratelimit", "user rate", "ratelimitexceeded",
                                  "quotaexceeded", "backenderror", "internalerror",
                                  "exceeded", "rate limit"))

def _should_split_payload(e: Exception) -> bool:
    s = str(e).lower()
    return any(k in s for k in ("request payload", "too large", "invalidargument",
                                "bad request", "limit", "exceeds", "exceed"))

def _backoff_sleep(attempt, base=1.3, cap=30.0):
    delay = min(cap, (base ** attempt)) * (1 + random.random()*0.35)
    time.sleep(delay)

def _rows_in_delete_request(req):
    try:
        r = req["deleteDimension"]["range"]
        return max(0, int(r["endIndex"]) - int(r["startIndex"]))
    except Exception:
        return 0

# ── AUTENTICACIÓN ───────────────────────────────────────────────────────────────
creds = Credentials.from_service_account_file(
    CREDS_PATH,
    scopes=[
        "https://www.googleapis.com/auth/drive",
        "https://www.googleapis.com/auth/spreadsheets",
    ],
)
drive  = build("drive", "v3", credentials=creds)
gc     = gspread.authorize(creds)

# Abrir Piloto y resolver columna AUXILIAR por nombre
piloto_ss = with_retry(gc.open_by_key, PILOTO_BASE_ID)
piloto_ws = with_retry(piloto_ss.worksheet, PILOTO_SHEET_NAME)
COL_LIMPIAR = get_col_index_by_header(piloto_ws, COL_LIMPIAR_NAME, header_row=HEADER_ROW)
COL_LIMPIAR_LET = col_to_letter(COL_LIMPIAR)

# Índice rápido de Piloto: valor (col B) -> [filas]
piloto_colB = with_retry(piloto_ws.col_values, COL_COMPARAR)
piloto_index = {}
for i, val in enumerate(piloto_colB, start=1):
    v = '' if val is None else str(val).strip()
    if not v:
        continue
    piloto_index.setdefault(v, []).append(i)

# ── DRIVE: LISTAR OPERADORES ────────────────────────────────────────────────────
def listar_operadores():
    query = (
        f"'{OPERADORES_FOLDER_ID}' in parents "
        "and mimeType='application/vnd.google-apps.spreadsheet' "
        "and name contains 'OPERADOR_'"
    )
    def _list():
        return drive.files().list(q=query, fields="files(id,name)").execute()
    resp = with_retry(_list)
    return {f["name"]: (f["id"], f["name"]) for f in resp.get("files", [])}

# ── ESCANEO ─────────────────────────────────────────────────────────────────────
def _scan_uno(op_name, op_id):
    """Escanea una hoja de operador (solo B2:B) devolviendo strings normalizados."""
    gc_local = gspread.authorize(creds)  # cliente por hilo
    op_ss = with_retry(gc_local.open_by_key, op_id)
    op_ws = with_retry(lambda: op_ss.worksheets()[0])

    vals = with_retry(
        op_ws.get, 'B2:B',
        value_render_option='FORMATTED_VALUE',
        major_dimension='ROWS'
    )
    def norm_cell(x):
        if x is None:
            return ''
        return str(x).strip()
    colB = [norm_cell(r[0] if r else '') for r in vals]

    coincid = []
    for i, v in enumerate(colB, start=2):  # fila real en sheet
        if v and v in piloto_index:
            fila_p = piloto_index[v][0]  # primera ocurrencia
            coincid.append((op_name, op_id, i, fila_p, v))
    return coincid

def escanear_coincidencias(ops_sel, set_status, on_scan_pct, parallel=False, max_workers=6):
    """
    on_scan_pct(pct_int 0..20) — actualiza porcentaje total asignando 0–20% al escaneo.
    """
    coincidencias = []
    total_files = len(ops_sel)
    if total_files == 0:
        on_scan_pct(20)  # nada que escanear
        return coincidencias

    done = 0
    def step():
        nonlocal done
        done += 1
        pct = int((done / total_files) * 20)  # 0..20%
        on_scan_pct(min(20, max(0, pct)))

    set_status(f"Escaneando {total_files} archivo(s)…")

    if not parallel or total_files <= 1:
        for op_name, (op_id, _) in ops_sel.items():
            coincidencias.extend(_scan_uno(op_name, op_id))
            step()
    else:
        with ThreadPoolExecutor(max_workers=min(max_workers, total_files)) as ex:
            futs = {ex.submit(_scan_uno, op_name, op_id): op_name
                    for op_name, (op_id, _) in ops_sel.items()}
            for fut in as_completed(futs):
                try:
                    coincidencias.extend(fut.result())
                except Exception as e:
                    set_status(f"[{futs[fut]}] Error de escaneo: {e}")
                finally:
                    step()

    set_status(f"Escaneo finalizado. Coincidencias: {len(coincidencias)}")
    on_scan_pct(20)  # cerrar fase al 20%
    return coincidencias

# ── PROCESAMIENTO (OPTIMIZADO EN BORRADO) ───────────────────────────────────────
def procesar_cambios(coincidencias, set_status,
                      on_process_pct, fast=True, limpiar_todas=False, solo_base=False):
    """
    on_process_pct(pct_int 20..100) — actualiza porcentaje total (20–100%).
    En Solo BASE, el 80% depende de celdas AUXILIAR limpiadas; sino, de filas de operador procesadas.
    """
    # Agrupar por operador
    grupos = {}  # (op_name, op_id) -> [(row_op, row_piloto, val), ...]
    for op_name, op_id, r_op, r_p, val in coincidencias:
        grupos.setdefault((op_name, op_id), []).append((r_op, r_p, val))

    # PASO 0: limpiar AUXILIAR en BASE (una vez)
    try:
        col = COL_LIMPIAR_LET
        if limpiar_todas:
            valores = {val for (_, _, _, _, val) in coincidencias}
            filas_piloto = sorted({r for v in valores for r in piloto_index.get(v, [])})
        else:
            filas_piloto = sorted({r_p for (_, _, r_p, _, _) in coincidencias})

        total_base_cells = max(1, len(filas_piloto))  # evitar div/0
        cleaned = 0

        CHUNK = 5000
        for i in range(0, len(filas_piloto), CHUNK):
            parte = filas_piloto[i:i+CHUNK]
            ranges = [f"{col}{r}:{col}{r}" for r in parte]
            for attempt in range(1, 6):
                try:
                    with_retry(piloto_ws.batch_clear, ranges, retries=1)
                    break
                except Exception as e:
                    if _is_rate_limit_error(e):
                        _backoff_sleep(attempt)
                        continue
                    if _should_split_payload(e) and len(parte) > 1:
                        mid = len(parte)//2
                        with_retry(piloto_ws.batch_clear, [f"{col}{r}:{col}{r}" for r in parte[:mid]], retries=1)
                        with_retry(piloto_ws.batch_clear, [f"{col}{r}:{col}{r}" for r in parte[mid:]], retries=1)
                        break
                    raise
            cleaned += len(parte)
            if solo_base:
                # Progreso 20..100% mapeado a AUXILIAR en BASE
                pct = 20 + int((cleaned / total_base_cells) * 80)
                on_process_pct(min(100, max(20, pct)))
        set_status(f'AUXILIAR limpiada en BASE: {cleaned} celdas.')
    except Exception as e:
        set_status(f"[WARN] Falló limpieza de AUXILIAR en BASE: {e}")

    if solo_base:
        on_process_pct(100)
        # Log mínimo
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        os.makedirs(LOGS_DIR, exist_ok=True)
        log_path = os.path.join(LOGS_DIR, f"limpieza_auxiliar_base_{timestamp}.txt")
        with open(log_path, "w", encoding="utf-8") as log:
            log.write(f"Start: {datetime.now()}\n")
            log.write(f'AUXILIAR ({COL_LIMPIAR_LET}) limpiada en {cleaned} celdas de BASE.\n')
            log.write(f"End: {datetime.now()}\n")
        return log_path

    # PASO 1: procesar operadores (progreso por fila de operador)
    total_rows = max(1, len(coincidencias))
    processed = 0

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs(LOGS_DIR, exist_ok=True)
    log_path = os.path.join(LOGS_DIR, f"limpieza_operadores_{timestamp}.txt")

    with open(log_path, "w", encoding="utf-8") as log:
        log.write(f"Start: {datetime.now()}\n")
        log.write(f"Total filas (coincidencias) a procesar: {len(coincidencias)}\n")

        def tick(n):
            nonlocal processed
            processed += n
            pct = 20 + int((processed / total_rows) * 80)  # 20..100%
            on_process_pct(min(100, max(20, pct)))

        for (op_name, op_id), items in grupos.items():
            set_status(f"Procesando {op_name}…")

            try:
                gc_local = gspread.authorize(creds)
                op_ss = with_retry(gc_local.open_by_key, op_id)
                op_ws = with_retry(lambda: op_ss.worksheets()[0])
            except Exception as e:
                log.write(f"[{op_name}][ERROR] Abrir hoja: {e}\n")
                continue

            filas_op = [r_op for (r_op, _, _) in items]
            bloques = agrupar_contiguos(filas_op)

            sheet_id = op_ws.id
            delete_reqs = []
            for (s, e) in sorted(bloques, key=lambda x: x[0], reverse=True):
                delete_reqs.append({
                    "deleteDimension": {
                        "range": {
                            "sheetId": sheet_id,
                            "dimension": "ROWS",
                            "startIndex": s - 1,
                            "endIndex": e,
                        }
                    }
                })

            def batch_delete_chunked(requests, depth=0, max_depth=8):
                if not requests:
                    return 0
                rows_here = sum(_rows_in_delete_request(r) for r in requests)
                for attempt in range(1, 6):
                    try:
                        with_retry(op_ss.batch_update, {"requests": requests}, retries=1)
                        tick(rows_here)
                        return rows_here
                    except Exception as e:
                        if _should_split_payload(e) and len(requests) > 1 and depth < max_depth:
                            mid = len(requests)//2
                            left  = batch_delete_chunked(requests[:mid], depth+1, max_depth)
                            right = batch_delete_chunked(requests[mid:],  depth+1, max_depth)
                            return left + right
                        if _is_rate_limit_error(e):
                            _backoff_sleep(attempt)
                            continue
                        raise
                if len(requests) > 1 and depth < max_depth:
                    mid = len(requests)//2
                    left  = batch_delete_chunked(requests[:mid], depth+1, max_depth)
                    right = batch_delete_chunked(requests[mid:],  depth+1, max_depth)
                    return left + right
                else:
                    raise RuntimeError("batchUpdate deleteDimension falló tras reintentos.")

            borradas = 0
            try:
                if fast and delete_reqs:
                    borradas = batch_delete_chunked(delete_reqs)
                    log.write(f"[{op_name}] Deleted {borradas} filas (bloques)\n")
            except Exception as e:
                log.write(f"[{op_name}][WARN] deleteDimension por bloques falló: {e}\n")

            restantes = sum(e - s + 1 for (s, e) in bloques) - borradas
            if restantes > 0:
                try:
                    try:
                        end_col = col_to_letter(op_ws.col_count or 26)
                    except Exception:
                        end_col = "Z"
                    ranges_clear = [f"A{s}:{end_col}{e}" for (s, e) in bloques]

                    CHUNK = 200
                    total_cleared = 0
                    for i in range(0, len(ranges_clear), CHUNK):
                        parte = ranges_clear[i:i+CHUNK]
                        for attempt in range(1, 6):
                            try:
                                with_retry(op_ws.batch_clear, parte, retries=1)
                                break
                            except Exception as e:
                                if _is_rate_limit_error(e):
                                    _backoff_sleep(attempt)
                                    continue
                                if _should_split_payload(e) and len(parte) > 1:
                                    mid = len(parte)//2
                                    with_retry(op_ws.batch_clear, parte[:mid], retries=1)
                                    with_retry(op_ws.batch_clear, parte[mid:], retries=1)
                                    break
                                raise
                        filas_parte = 0
                        for r in parte:
                            a, b = r.split(":")      # A12:Z20
                            filas_parte += int(b[1:]) - int(a[1:]) + 1
                        total_cleared += filas_parte
                        tick(filas_parte)

                    log.write(f"[{op_name}] Cleared {total_cleared} filas (bloques)\n")
                    restantes -= total_cleared
                except Exception as e2:
                    log.write(f"[{op_name}][WARN] batchClear por bloques falló: {e2}\n")

            if restantes > 0:
                for r_op in sorted(filas_op, reverse=True):
                    try:
                        with_retry(op_ws.delete_rows, r_op)
                        log.write(f"[{op_name}] Deleted row {r_op}\n")
                    except Exception:
                        try:
                            end_col = col_to_letter(op_ws.col_count or 26)
                            rng = f"A{r_op}:{end_col}{r_op}"
                            with_retry(op_ws.batch_clear, [rng])
                            log.write(f"[{op_name}] Cleared row {r_op} (fallback)\n")
                        except Exception as e3:
                            log.write(f"[{op_name}][ERROR] No se pudo procesar row {r_op}: {e3}\n")
                    finally:
                        tick(1)

            time.sleep(0.1)

        log.write(f"End: {datetime.now()}\n")

    on_process_pct(100)
    return log_path

# ── UI TKINTER (solo porcentaje + estado) ───────────────────────────────────────
def main():
    ops = listar_operadores()
    if not ops:
        messagebox.showerror("Error", "No se encontraron archivos OPERADOR_.")
        sys.exit(1)

    root = tk.Tk()
    root.title("Limpiar Operadores")
    root.geometry("560x360")

    # Opciones
    fast_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(root, text="Modo rápido (paralelo + lotes)", variable=fast_var)\
        .pack(anchor="w", padx=8, pady=(8, 0))

    limpiar_todas_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(root, text='Limpiar "AUXILIAR" en TODAS las filas con el mismo valor (col B)',
                    variable=limpiar_todas_var)\
        .pack(anchor="w", padx=8, pady=(0, 0))

    solo_base_var = tk.BooleanVar(value=False)
    ttk.Checkbutton(root, text='Solo actualizar "AUXILIAR" en BASE (no tocar operadores)',
                    variable=solo_base_var)\
        .pack(anchor="w", padx=8, pady=(0, 8))

    ttk.Label(root, text="Seleccioná archivos OPERADOR_:", anchor="w").pack(fill="x", padx=8, pady=(0, 2))
    lb = tk.Listbox(root, selectmode=tk.MULTIPLE, height=8)
    for name in sorted(ops):
        lb.insert(tk.END, name)
    lb.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

    # Porcentaje (único)
    percent_var = tk.StringVar(value="Progreso: 0%")
    ttk.Label(root, textvariable=percent_var, font=("TkDefaultFont", 12, "bold")).pack(padx=8, pady=(0, 4))

    # Estado
    status_var = tk.StringVar(value="Listo.")
    ttk.Label(root, textvariable=status_var, anchor="w").pack(fill="x", padx=8, pady=(0, 8))

    # Botones
    btn_frame = ttk.Frame(root)
    btn_frame.pack(fill="x", padx=8, pady=(0, 8))
    btn_proc = ttk.Button(btn_frame, text="Procesar", state="normal")
    btn_proc.pack(side="left", padx=(0, 6))
    ttk.Button(btn_frame, text="Salir", command=root.destroy).pack(side="right")

    # Helpers UI
    def set_status(text: str):
        root.after(0, lambda: status_var.set(text))

    def set_percent(pct: int):
        pct = max(0, min(100, int(pct)))
        root.after(0, lambda: percent_var.set(f"Progreso: {pct}%"))

    def worker():
        try:
            sel_names = [lb.get(i) for i in lb.curselection()]
            if not sel_names:
                set_status("Seleccione al menos un archivo.")
                messagebox.showwarning("Aviso", "Ningún archivo seleccionado.")
                return
            ops_sel = {n: ops[n] for n in sel_names}

            # 1) Escaneo → 0..20%
            set_percent(0)
            coincidencias = escanear_coincidencias(
                ops_sel,
                set_status=set_status,
                on_scan_pct=set_percent,
                parallel=fast_var.get(),
                max_workers=6,
            )

            if not coincidencias:
                set_percent(100)  # no hay nada que hacer
                messagebox.showinfo("Info", "No se encontraron coincidencias.")
                set_status("Sin coincidencias.")
                return

            # Confirmación
            msg = (f"Se encontraron {len(coincidencias)} coincidencias.\n"
                   f'Columna a limpiar: "{COL_LIMPIAR_NAME}" ({COL_LIMPIAR_LET}).\n'
                   f"¿Desea aplicar los cambios?")
            ok = messagebox.askyesno("Confirmar", msg)
            if not ok:
                set_status("Operación cancelada por el usuario.")
                return

            # 2) Procesamiento → 20..100%
            def on_process_pct(pct):
                set_percent(pct)

            set_status("Procesando…")
            logf = procesar_cambios(
                coincidencias,
                set_status=set_status,
                on_process_pct=on_process_pct,
                fast=fast_var.get(),
                limpiar_todas=limpiar_todas_var.get(),
                solo_base=solo_base_var.get(),
            )
            set_percent(100)
            messagebox.showinfo("Listo", f"Proceso finalizado.\nLog: {logf}")
            set_status("Listo.")
        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un error:\n{e}")
            set_status(f"Error: {e}")
            set_percent(0)
        finally:
            root.after(0, lambda: btn_proc.config(state="normal"))

    def on_click_procesar():
        btn_proc.config(state="disabled")
        set_percent(0)
        set_status("Preparando…")
        threading.Thread(target=worker, daemon=True).start()

    btn_proc.config(command=on_click_procesar)
    root.mainloop()

if __name__ == "__main__":
    main()

