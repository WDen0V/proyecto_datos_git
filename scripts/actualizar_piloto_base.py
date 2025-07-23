#!/usr/bin/env python3
"""
Script: actualizar_piloto_base.py
Autor: ChatGPT (OpenAI)

Sincroniza datos desde la hoja «Hoja 1» del archivo «Envíos whatsapp»
(ID 1tNx0QKShleS_lgn2keylUgT2YYSSjC9iwch2FW6I3AE, ya convertido a
Google Sheets) hacia la hoja «BASE» del archivo «piloto_base»
(ID 11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ).

Funcionalidad principal
----------------------
1. Procesa solo las filas donde la columna «Enviado» (F) no está vacía.
2. Si «¿SE ENTABLÓ CONTACTO?» (N) está vacía la rellena con «NO».
3. Busca coincidencias de DNI (L ↔ B). Si hay coincidencia, copia datos
   según el mapeo de columnas y agrega «WH» como sufijo en J.
4. Registra los DNIs sin coincidencia en logs/sin_coincidencia_*.txt.
5. Elimina en bloque las filas ya volcadas de «Envíos whatsapp».
6. Implementa reintentos (6) con cuenta regresiva (70 s + 30 s).
7. Minimiza llamadas usando batchUpdate.

Requisitos
~~~~~~~~~~
    pip install gspread google-auth google-api-python-client tqdm

Estructura del proyecto
~~~~~~~~~~~~~~~~~~~~~~~
proyecto_datos/
├─ config/creds.json
├─ logs/
└─ scripts/actualizar_piloto_base.py
"""

from __future__ import annotations

import os
import sys
import time
import logging
from datetime import datetime
from typing import Dict, List

import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from tqdm import tqdm

# ╭──────────────────────── CONSTANTES ────────────────────────╮
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "creds.json")
LOG_DIR = os.path.join(BASE_DIR, "logs")

ENV_ID = "1tNx0QKShleS_lgn2keylUgT2YYSSjC9iwch2FW6I3AE"  # Envíos whatsapp
ENV_SHEET = "Hoja 1"
PIL_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"  # piloto_base
PIL_SHEET = "BASE"

RETRY_ATTEMPTS = 6
RETRY_DELAY_START = 70  # segundos
RETRY_DELAY_STEP = 30

# Índices de columnas (0‑based)
COL_ENVIADO = 5        # F
COL_CONTACTO = 13      # N
COL_DNI_ENV = 11       # L
COL_DNI_PIL = 1        # B

MAPEO: Dict[int, int] = {
    12: 6,   # M → G
    14: 11,  # O → L
    15: 18,  # P → S
    16: 14,  # Q → O
    17: 12,  # R → M
    18: 19,  # S → T
    19: 3,   # T → D
    20: 10,  # U → K
    21: 16,  # V → Q
}

# ╰────────────────────────────────────────────────────────────╯


def countdown(seconds: int, label: str) -> None:
    """Muestra una barra de progreso por `seconds` segundos."""
    for _ in tqdm(range(seconds), desc=label, unit="s", leave=False):
        time.sleep(1)


def retryable(func):
    """Decorador para reintentos automáticos con back‑off."""

    def wrapper(*args, **kwargs):
        delay = RETRY_DELAY_START
        for attempt in range(1, RETRY_ATTEMPTS + 1):
            try:
                return func(*args, **kwargs)
            except HttpError as err:
                if attempt == RETRY_ATTEMPTS:
                    raise
                print(f"[HttpError] intento {attempt}/{RETRY_ATTEMPTS}: {err}. Esperando {delay}s…")
                countdown(delay, "Reintento")
                delay += RETRY_DELAY_STEP
            except Exception as exc:
                if attempt == RETRY_ATTEMPTS:
                    raise
                print(f"[Error] intento {attempt}/{RETRY_ATTEMPTS}: {exc}. Esperando {delay}s…")
                countdown(delay, "Reintento")
                delay += RETRY_DELAY_STEP

    return wrapper


def setup_logging() -> str:
    os.makedirs(LOG_DIR, exist_ok=True)
    fname = datetime.now().strftime("sin_coincidencia_%Y%m%d_%H%M%S.txt")
    logfile = os.path.join(LOG_DIR, fname)
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        handlers=[logging.FileHandler(logfile, encoding="utf-8"), logging.StreamHandler(sys.stdout)],
    )
    return logfile


@retryable
def get_gspread_client() -> gspread.Client:
    creds = Credentials.from_service_account_file(
        CONFIG_PATH,
        scopes=[
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ],
    )
    return gspread.authorize(creds)


@retryable
def open_ws(gc: gspread.Client, ss_id: str, sheet: str) -> gspread.Worksheet:
    return gc.open_by_key(ss_id).worksheet(sheet)


@retryable
def batch_update(service, ss_id: str, payload: List[Dict]):
    if payload:
        body = {"valueInputOption": "USER_ENTERED", "data": payload}
        service.spreadsheets().values().batchUpdate(spreadsheetId=ss_id, body=body).execute()


@retryable
def delete_rows(ws: gspread.Worksheet, rows: List[int]):
    for r in rows:
        ws.delete_rows(r)


def get_sheets_service():
    creds = Credentials.from_service_account_file(CONFIG_PATH, scopes=["https://www.googleapis.com/auth/spreadsheets"])
    return build("sheets", "v4", credentials=creds, cache_discovery=False)


def main() -> None:
    print("\n=== Sincronización Envíos → piloto_base ===\n")
    logfile = setup_logging()

    gc = get_gspread_client()
    service = get_sheets_service()

    env_ws = open_ws(gc, ENV_ID, ENV_SHEET)
    pil_ws = open_ws(gc, PIL_ID, PIL_SHEET)

    env_values = env_ws.get_all_values()
    pil_values = pil_ws.get_all_values()

    if not env_values or not pil_values:
        print("No se pudieron leer datos. Abortando…")
        return

    # DNI → fila en piloto (1‑based)
    dni2row: Dict[str, int] = {
        row[COL_DNI_PIL].strip(): idx
        for idx, row in enumerate(pil_values[1:], start=2)
        if row[COL_DNI_PIL].strip()
    }

    up_pil: List[Dict] = []
    up_env: List[Dict] = []
    filas_borrar: List[int] = []
    sin_match: List[str] = []

    for env_idx, row in enumerate(tqdm(env_values[1:], desc="Filas procesadas", unit="fila"), start=2):
        if not row[COL_ENVIADO].strip():
            continue  # Saltar no enviados

        # Columna N
        contacto_val = row[COL_CONTACTO].strip() or "NO"
        if contacto_val == "NO" and not row[COL_CONTACTO].strip():
            up_env.append({"range": f"{ENV_SHEET}!N{env_idx}:N{env_idx}", "values": [["NO"]]})

        dni = row[COL_DNI_ENV].strip()
        if dni in dni2row:
            pil_row = dni2row[dni]
            # Copiar campos mapeados
            for src_i, dst_i in MAPEO.items():
                val = row[src_i].strip()
                a1 = gspread.utils.rowcol_to_a1(pil_row, dst_i + 1)
                up_pil.append({"range": f"{PIL_SHEET}!{a1}:{a1}", "values": [[val]]})
            # N → J + WH
            nj_val = contacto_val + "WH"
            a1j = gspread.utils.rowcol_to_a1(pil_row, 10)  # J
            up_pil.append({"range": f"{PIL_SHEET}!{a1j}:{a1j}", "values": [[nj_val]]})

            filas_borrar.append(env_idx)
        else:
            sin_match.append(dni)

    print("\nAplicando cambios …")
    batch_update(service, PIL_ID, up_pil)
    batch_update(service, ENV_ID, up_env)

    if filas_borrar:
        print("Eliminando filas procesadas en Envíos …")
        for r in tqdm(sorted(filas_borrar, reverse=True), desc="Eliminando", unit="fila"):
            delete_rows(env_ws, [r])

    if sin_match:
        logging.info("DNIs sin coincidencia en piloto_base:")
        for d in sin_match:
            logging.info(d)
        print(f"Se registraron {len(sin_match)} DNIs sin coincidencia en {logfile}.")

    print("\nProceso completado. ¡Listo!\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nProceso interrumpido por el usuario.")

