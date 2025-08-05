#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/limpiar_operadores.py

Flujo:
1) Lista archivos OPERADOR_ en carpeta de Drive.
2) UI Tkinter: multiselección de archivos, 2 barras de progreso (Escaneo y Procesamiento) y estado en vivo.
3) Escaneo:
   - Compara columna B (operadores) vs columna B de "BASE" en Piloto.
   - Construye índice (valor -> lista de filas en Piloto) para O(1).
4) Confirmación y Procesamiento:
   a) En Piloto: limpia columna N (batch_clear) para coincidencias.
   b) En Operador: intenta delete_rows; si falla, limpia el contenido de la fila.
5) Reintentos con backoff en todas las llamadas a API.
6) Log detallado en logs/.
"""

import os
import sys
import time
import threading
from datetime import datetime
import tkinter as tk
from tkinter import messagebox, ttk

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import gspread
from gspread.exceptions import APIError

# ── CONFIGURACIÓN ────────────────────────────────────────────────────────────────
PILOTO_BASE_ID       = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
PILOTO_SHEET_NAME    = "BASE"
OPERADORES_FOLDER_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"

# BASE_DIR = .../proyecto/  (ajusta según tu estructura)
BASE_DIR   = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CREDS_PATH = os.path.join(BASE_DIR, "config", "creds.json")
LOGS_DIR   = os.path.join(BASE_DIR, "logs")

# Columnas (1-based)
COL_COMPARAR = 2   # B
COL_LIMPIAR  = 14  # N

# ── UTILS ────────────────────────────────────────────────────────────────────────
def col_to_letter(n: int) -> str:
    """Convierte un índice de columna (1-based) a letra estilo Excel."""
    result = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result

def with_retry(fn, *args, retries=5, delay=3, backoff=2, **kwargs):
    """Ejecuta fn(*args, **kwargs) con reintentos y backoff exponencial."""
    wait = delay
    for attempt in range(1, retries + 1):
        try:
            return fn(*args, **kwargs)
        except (APIError, HttpError, gspread.exceptions.GSpreadException, OSError) as e:
            if attempt == retries:
                raise
            time.sleep(wait)
            wait *= backoff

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
piloto_ss = with_retry(gc.open_by_key, PILOTO_BASE_ID)
piloto_ws = with_retry(piloto_ss.worksheet, PILOTO_SHEET_NAME)

# Precachear columna B de Piloto y armar índice valor -> [filas]
piloto_colB = with_retry(piloto_ws.col_values, COL_COMPARAR)
# Mapa: valor -> lista de filas (por si hubiera duplicados)
piloto_index = {}
for i, val in enumerate(piloto_colB, start=1):
    v = (val or "").strip()
    if not v:
        continue
    piloto_index.setdefault(v, []).append(i)

# ── DRIVE: LISTAR OPERADORES ────────────────────────────────────────────────────
def listar_operadores():
    """
    Devuelve dict {nombre: (id, name)} para archivos spreadsheet en la carpeta,
    cuyo nombre contiene 'OPERADOR_'.
    """
    query = (
        f"'{OPERADORES_FOLDER_ID}' in parents "
        "and mimeType='application/vnd.google-apps.spreadsheet' "
        "and name contains 'OPERADOR_'"
    )
    def _list():
        return drive.files().list(q=query, fields="files(id,name)").execute()
    resp = with_retry(_list)
    out = {}
    for f in resp.get("files", []):
        out[f["name"]] = (f["id"], f["name"])
    return out

# ── ESCANEO ─────────────────────────────────────────────────────────────────────
def escanear_coincidencias(ops_sel, on_progress_file, on_progress_row, set_status):
    """
    Escanea coincidencias en operator sheets:
      ops_sel: dict nombre -> (file_id, name)
    Devuelve lista: [(op_name, op_id, row_idx_operador, fila_piloto, valor), ...]
    on_progress_file(current, total)
    on_progress_row(current, total)
    set_status(text)
    """
    coincidencias = []
    total_files = len(ops_sel)
    on_progress_file(0, max(total_files, 1))

    for f_idx, (op_name, (op_id, _)) in enumerate(ops_sel.items(), start=1):
        set_status(f"Escaneando {op_name} ({f_idx}/{total_files})…")
        on_progress_file(f_idx, total_files)

        # Abrir worksheet (primera hoja)
        op_ss = with_retry(gc.open_by_key, op_id)
        op_ws = with_retry(lambda: op_ss.worksheets()[0])

        # Descargar todas las filas
        rows = with_retry(op_ws.get_all_values)
        if not rows:
            continue

        # Filas de datos (saltear header)
        data_rows = rows[1:]
        on_progress_row(0, max(len(data_rows), 1))

        for r_idx, row in enumerate(data_rows, start=2):
            on_progress_row(r_idx - 1, max(len(data_rows), 1))
            try:
                val = (row[COL_COMPARAR - 1] if len(row) >= COL_COMPARAR else "").strip()
            except Exception:
                val = ""
            if not val:
                continue

            if val in piloto_index:
                # Si hay duplicados en Piloto, se toma la primera ocurrencia.
                fila_p = piloto_index[val][0]
                coincidencias.append((op_name, op_id, r_idx, fila_p, val))

        # Reset barra de filas al final del archivo
        on_progress_row(0, 1)

    set_status(f"Escaneo finalizado. Coincidencias: {len(coincidencias)}")
    return coincidencias

# ── PROCESAMIENTO ───────────────────────────────────────────────────────────────
def procesar_cambios(coincidencias, on_progress_proc, set_status):
    """
    Aplica cambios:
      - Limpia N en Piloto (batch_clear por bloques por operador).
      - En operador: delete_rows descendente; fallback limpiar rango.
    """
    # Agrupar por operador
    grupos = {}  # (op_name, op_id) -> [(row_op, row_piloto, val), ...]
    for op_name, op_id, r_op, r_p, val in coincidencias:
        grupos.setdefault((op_name, op_id), []).append((r_op, r_p, val))

    total_ops = len(grupos)
    on_progress_proc(0, max(total_ops, 1))
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs(LOGS_DIR, exist_ok=True)
    log_path = os.path.join(LOGS_DIR, f"limpieza_operadores_{timestamp}.txt")

    with open(log_path, "w", encoding="utf-8") as log:
        log.write(f"Start: {datetime.now()}\n")
        log.write(f"Total operadores a procesar: {total_ops}\n")

        for idx, ((op_name, op_id), items) in enumerate(grupos.items(), start=1):
            set_status(f"Procesando {op_name} ({idx}/{total_ops})…")
            on_progress_proc(idx, total_ops)

            # 1) Limpiar columna N en Piloto (batch_clear)
            try:
                ranges = [f"{col_to_letter(COL_LIMPIAR)}{r_p}" for _, r_p, _ in items]
                # Spreadsheet-level batch_clear
                with_retry(piloto_ss.batch_clear, ranges)
                for _, r_p, val in items:
                    log.write(f"[Piloto] Cleared N{r_p} val={val}\n")
            except Exception as e:
                log.write(f"[Piloto][ERROR] batch_clear: {e}\n")

            # 2) Operador: borrar fila o limpiar contenido
            try:
                op_ss = with_retry(gc.open_by_key, op_id)
                op_ws = with_retry(lambda: op_ss.worksheets()[0])
            except Exception as e:
                log.write(f"[{op_name}][ERROR] Abrir hoja: {e}\n")
                continue

            # Importante: borrar de mayor a menor para no desfasar índices
            for r_op, _, val in sorted(items, key=lambda x: x[0], reverse=True):
                try:
                    with_retry(op_ws.delete_rows, r_op)
                    log.write(f"[{op_name}] Deleted row {r_op} val={val}\n")
                except Exception as e:
                    # Fallback: limpiar contenido de la fila completa
                    try:
                        end_col = col_to_letter(op_ws.col_count)
                        rng = f"A{r_op}:{end_col}{r_op}"
                        with_retry(op_ws.batch_clear, [rng])
                        log.write(f"[{op_name}] Cleared row {r_op} val={val} (fallback)\n")
                    except Exception as e2:
                        log.write(f"[{op_name}][ERROR] Fallback clear row {r_op}: {e2}\n")
                # Pequeño descanso para evitar rate limiting agresivo
                time.sleep(1)

        log.write(f"End: {datetime.now()}\n")

    set_status("Procesamiento finalizado.")
    return log_path

# ── UI TKINTER ──────────────────────────────────────────────────────────────────
def main():
    ops = listar_operadores()
    if not ops:
        messagebox.showerror("Error", "No se encontraron archivos OPERADOR_.")
        sys.exit(1)

    root = tk.Tk()
    root.title("Limpiar Operadores")
    root.geometry("540x520")

    # Selección
    ttk.Label(root, text="Seleccioná archivos OPERADOR_:", anchor="w").pack(fill="x", padx=8, pady=(8, 2))

    lb = tk.Listbox(root, selectmode=tk.MULTIPLE, height=10)
    for name in sorted(ops):
        lb.insert(tk.END, name)
    lb.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

    # Progreso de ESCANEO (archivo y fila)
    frm_scan = ttk.LabelFrame(root, text="Escaneo")
    frm_scan.pack(fill="x", padx=8, pady=4)

    ttk.Label(frm_scan, text="Archivos:").pack(anchor="w", padx=8, pady=(6, 0))
    pb_scan_files = ttk.Progressbar(frm_scan, length=480, mode="determinate", maximum=1, value=0)
    pb_scan_files.pack(padx=8, pady=4)

    ttk.Label(frm_scan, text="Filas (archivo actual):").pack(anchor="w", padx=8, pady=(6, 0))
    pb_scan_rows = ttk.Progressbar(frm_scan, length=480, mode="determinate", maximum=1, value=0)
    pb_scan_rows.pack(padx=8, pady=(0, 8))

    # Progreso de PROCESAMIENTO
    frm_proc = ttk.LabelFrame(root, text="Procesamiento")
    frm_proc.pack(fill="x", padx=8, pady=4)

    ttk.Label(frm_proc, text="Operadores:").pack(anchor="w", padx=8, pady=(6, 0))
    pb_proc = ttk.Progressbar(frm_proc, length=480, mode="determinate", maximum=1, value=0)
    pb_proc.pack(padx=8, pady=(0, 8))

    # Estado
    status_var = tk.StringVar(value="Listo.")
    lbl_status = ttk.Label(root, textvariable=status_var, anchor="w")
    lbl_status.pack(fill="x", padx=8, pady=6)

    # Botones
    btn_frame = ttk.Frame(root)
    btn_frame.pack(fill="x", padx=8, pady=(0, 8))

    btn_proc = ttk.Button(btn_frame, text="Procesar", state="normal")
    btn_proc.pack(side="left", padx=(0, 6))

    btn_salir = ttk.Button(btn_frame, text="Salir", command=root.destroy)
    btn_salir.pack(side="right")

    # Helpers seguros para UI desde hilo
    def set_status(text: str):
        root.after(0, lambda: status_var.set(text))

    def set_scan_files(cur, tot):
        def _upd():
            pb_scan_files.configure(maximum=tot)
            pb_scan_files["value"] = cur
        root.after(0, _upd)

    def set_scan_rows(cur, tot):
        def _upd():
            pb_scan_rows.configure(maximum=tot)
            pb_scan_rows["value"] = cur
        root.after(0, _upd)

    def set_proc(cur, tot):
        def _upd():
            pb_proc.configure(maximum=tot)
            pb_proc["value"] = cur
        root.after(0, _upd)

    def worker():
        try:
            # Selección
            sel_names = [lb.get(i) for i in lb.curselection()]
            if not sel_names:
                set_status("Seleccione al menos un archivo.")
                messagebox.showwarning("Aviso", "Ningún archivo seleccionado.")
                return

            ops_sel = {n: ops[n] for n in sel_names}

            # 1) Escaneo
            set_status("Iniciando escaneo…")
            coincidencias = escanear_coincidencias(
                ops_sel,
                on_progress_file=set_scan_files,
                on_progress_row=set_scan_rows,
                set_status=set_status,
            )

            if not coincidencias:
                messagebox.showinfo("Info", "No se encontraron coincidencias.")
                set_status("Sin coincidencias.")
                return

            # Confirmación
            msg = f"Se encontraron {len(coincidencias)} coincidencias.\n¿Desea aplicar los cambios?"
            ok = messagebox.askyesno("Confirmar", msg)
            if not ok:
                set_status("Operación cancelada por el usuario.")
                return

            # 2) Procesamiento
            set_status("Procesando cambios…")
            logf = procesar_cambios(coincidencias, on_progress_proc=set_proc, set_status=set_status)
            messagebox.showinfo("Listo", f"Proceso finalizado.\nLog: {logf}")
            set_status("Listo.")
        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un error:\n{e}")
            set_status(f"Error: {e}")
        finally:
            root.after(0, lambda: btn_proc.config(state="normal"))

    def on_click_procesar():
        btn_proc.config(state="disabled")
        # Reset barras
        set_scan_files(0, 1)
        set_scan_rows(0, 1)
        set_proc(0, 1)
        set_status("Preparando…")
        t = threading.Thread(target=worker, daemon=True)
        t.start()

    btn_proc.config(command=on_click_procesar)

    root.mainloop()

if __name__ == "__main__":
    main()
