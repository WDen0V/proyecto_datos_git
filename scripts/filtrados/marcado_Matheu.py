#!/usr/bin/env python3
"""
marcar_matheu.py — versión 2
Marca “MATHEU” en columna G de hoja «BASE» cuando el DNI de columna B
coincida con un número de la primera columna de un CSV externo.

Estructura recomendada de carpetas:
proyecto_datos/
├── config/creds.json
├── logs/
└── scripts/filtrados/marcar_matheu.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from datetime import datetime

import pandas as pd
import gspread
from google.oauth2.service_account import Credentials

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

# ── CONFIGURACIÓN ──────────────────────────────────────────────────────────────
SPREADSHEET_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
WORKSHEET_NAME = "BASE"     # Cambiá si tu hoja se llama distinto
HEADER_ROWS = 1             # 1 = primera fila de encabezados; 0 = sin encabezado

CREDS_PATH = Path(__file__).resolve().parents[2] / "config" / "creds.json"
LOG_DIR = Path(__file__).resolve().parents[2] / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
# ───────────────────────────────────────────────────────────────────────────────


def auth_gsheets():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(CREDS_PATH, scopes=scopes)
    return gspread.authorize(creds)


def cargar_numeros_csv(csv_path: Path) -> set[str]:
    df = pd.read_csv(csv_path, header=None, usecols=[0], dtype=str)
    df[0] = df[0].str.strip()
    return set(df[0].dropna())


def procesar(csv_path: Path, log_widget: scrolledtext.ScrolledText):
    log = lambda m: (log_widget.insert(tk.END, m + "\n"), log_widget.see(tk.END))

    try:
        log("→ Autenticando con Google Sheets…")
        gc = auth_gsheets()
        sh = gc.open_by_key(SPREADSHEET_ID)
        ws = sh.worksheet(WORKSHEET_NAME)
        log(f"→ Hoja «{WORKSHEET_NAME}» abierta.")

        numeros_csv = cargar_numeros_csv(csv_path)
        log(f"→ CSV cargado ({len(numeros_csv)} números).")

        col_b = ws.col_values(2)   # B
        col_g = ws.col_values(7)   # G

        start_row = HEADER_ROWS + 1
        updates = []
        total_coinc = total_modif = 0

        for idx, val in enumerate(col_b[HEADER_ROWS:]):
            if val and val.strip() in numeros_csv:
                total_coinc += 1
                row_num = idx + start_row
                actual_g = col_g[row_num - 1] if row_num - 1 < len(col_g) else ""
                if not actual_g.strip():
                    updates.append(
                        {
                            "range": f"'{WORKSHEET_NAME}'!G{row_num}",
                            "values": [["MATHEU"]],
                        }
                    )
                    total_modif += 1

        if updates:
            body = {"valueInputOption": "RAW", "data": updates}
            #  ⬇️  Llamamos al endpoint correcto
            sh.values_batch_update(body)
            log(f"→ Celdas modificadas: {total_modif}")
        else:
            log("→ Ninguna celda necesitó actualización.")

        log(f"→ Coincidencias totales encontradas: {total_coinc}")
        log("✓ Proceso completado.")

    except Exception as exc:
        messagebox.showerror("Error", str(exc))
        log(f"⚠️  Error: {exc}")
        raise
    finally:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_path = LOG_DIR / f"marcar_matheu_{ts}.txt"
        with open(log_path, "w", encoding="utf-8") as fh:
            fh.write(log_widget.get("1.0", tk.END))
        log(f"(Log guardado en {log_path})")


# ── INTERFAZ TKINTER ──────────────────────────────────────────────────────────
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Marcar MATHEU en Piloto Base")
        self.geometry("700x520")
        self.csv_path: Path | None = None

        tk.Label(self, text="1. Seleccioná el CSV con los números",
                 font=("Helvetica", 11, "bold")).pack(pady=(12, 4))

        tk.Button(self, text="Examinar…", command=self.browse_csv).pack()

        self.csv_label = tk.Label(self, text="Sin archivo seleccionado", fg="grey")
        self.csv_label.pack(pady=(0, 12))

        self.btn_process = tk.Button(
            self, text="2. Procesar y actualizar hoja",
            command=self.run_process, state="disabled",
            width=32, height=2
        )
        self.btn_process.pack(pady=6)

        tk.Label(self, text="Log de ejecución:", font=("Helvetica", 10)).pack(
            anchor="w", padx=10)
        self.log = scrolledtext.ScrolledText(self, wrap=tk.WORD, height=15)
        self.log.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def browse_csv(self):
        path = filedialog.askopenfilename(
            title="Elegir archivo CSV",
            filetypes=[("CSV files", "*.csv"), ("Todos los archivos", "*.*")]
        )
        if path:
            self.csv_path = Path(path)
            self.csv_label.config(text=str(self.csv_path), fg="black")
            self.btn_process.config(state="normal")

    def run_process(self):
        if not self.csv_path:
            messagebox.showwarning("Sin CSV", "Seleccioná primero un archivo CSV.")
            return
        self.log.delete("1.0", tk.END)
        procesar(self.csv_path, self.log)


if __name__ == "__main__":
    try:
        import tkinter  # Verifica que Tkinter esté disponible.
    except ImportError:
        sys.exit("Tkinter no está instalado en tu intérprete de Python.")
    App().mainloop()
