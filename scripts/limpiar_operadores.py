#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje

"""
limpiar_operadores.py

Elimina de todas las hojas OPERADOR_ las filas cuyo DNI ya tenga
datos en ¿CONTACTADO? o ¿APOYA? dentro de la hoja BASE.

Uso:
    python limpiar_operadores.py            # ejecuta realmente los borrados
    python limpiar_operadores.py --dry-run  # solo muestra lo que haría
"""

import argparse
import logging
import os
import time
from pathlib import Path
from typing import List, Set

import gspread
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from tqdm import tqdm

# ------- CONFIGURACIÓN RÁPIDA ---------
BASE_SPREADSHEET_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
BASE_SHEET_NAME = "BASE"
OPERADORES_FOLDER_ID = "1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH"
LOG_PATH = Path(__file__).resolve().parents[1] / "logs" / "limpieza_operadores.txt"
CREDENTIALS_PATH = Path(__file__).resolve().parents[1] / "config" / "creds.json"
# --------------------------------------

def autorizar() -> tuple[gspread.Client, AuthorizedSession]:
    scopes = [
        "https://www.googleapis.com/auth/drive",
        "https://www.googleapis.com/auth/spreadsheets"
    ]
    creds = Credentials.from_service_account_file(CREDENTIALS_PATH, scopes=scopes)
    gc = gspread.authorize(creds)
    authed_session = AuthorizedSession(creds)
    return gc, authed_session

def obtener_dnis_completados(gc: gspread.Client) -> Set[str]:
    sh_base = gc.open_by_key(BASE_SPREADSHEET_ID).worksheet(BASE_SHEET_NAME)
    cabeceras = sh_base.row_values(1)
    col_dni = cabeceras.index("DNI") + 1
    col_contactado = cabeceras.index("¿CONTACTADO?") + 1
    col_apoya = cabeceras.index("¿APOYA?") + 1

    valores = sh_base.get_all_values()
    dnis = set()

    for fila in valores[1:]:
        contacto = fila[col_contactado - 1].strip() if len(fila) >= col_contactado else ""
        apoya = fila[col_apoya - 1].strip() if len(fila) >= col_apoya else ""
        if contacto or apoya:
            dni = fila[col_dni - 1].strip() if len(fila) >= col_dni else ""
            if dni:
                dnis.add(dni)

    return dnis

def listar_archivos_operador(sess: AuthorizedSession) -> List[dict]:
    drive = build("drive", "v3", credentials=sess.credentials)
    query = (
        f"'{OPERADORES_FOLDER_ID}' in parents and "
        "mimeType='application/vnd.google-apps.spreadsheet' and "
        "name contains 'OPERADOR_'"
    )
    archivos = []
    page_token = None
    while True:
        respuesta = drive.files().list(q=query,
                                       fields="nextPageToken, files(id, name)",
                                       pageToken=page_token).execute()
        archivos.extend(respuesta.get("files", []))
        page_token = respuesta.get("nextPageToken")
        if page_token is None:
            break
    return archivos

def limpiar_hoja_operador(gc: gspread.Client, ss_id: str, ss_name: str,
                          dnis_objetivo: Set[str], dry: bool) -> int:
    sh = gc.open_by_key(ss_id).get_worksheet(0)
    filas = sh.get_all_values()
    if not filas:
        print(f"⚠️  {ss_name}: hoja vacía, se omite.")
        return 0

    cabeceras = filas[0]
    if "DNI" not in cabeceras:
        print(f"⚠️  {ss_name}: no encontré columna DNI, se omite.")
        return 0
    col_dni = cabeceras.index("DNI") + 1

    indices_a_borrar = [
        i + 1 for i, fila in enumerate(filas[1:], start=1)
        if len(fila) >= col_dni and fila[col_dni - 1].strip() in dnis_objetivo
    ]
    if not indices_a_borrar:
        return 0

    rangos = []
    inicio = fin = None
    for idx in sorted(indices_a_borrar):
        if inicio is None:
            inicio = fin = idx
        elif idx == fin + 1:
            fin = idx
        else:
            rangos.append((inicio, fin))
            inicio = fin = idx
    if inicio is not None:
        rangos.append((inicio, fin))

    if not dry:
        for inicio, fin in reversed(rangos):
            sh.delete_rows(inicio, fin)

    return len(indices_a_borrar)

def main():
    parser = argparse.ArgumentParser(description="Limpia filas de operadores coincidentes por DNI")
    parser.add_argument("--dry-run", action="store_true", help="Muestra lo que haría sin borrar nada")
    args = parser.parse_args()

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=LOG_PATH, level=logging.INFO,
                        format="%(asctime)s — %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

    gc, authed_session = autorizar()
    print("➜ Obteniendo DNIs ya completados en BASE...")
    dnis_completados = obtener_dnis_completados(gc)
    print(f"   {len(dnis_completados):,} DNIs con datos en ¿CONTACTADO?/¿APOYA?")

    print("➜ Listando archivos OPERADOR_ en Drive...")
    archivos = listar_archivos_operador(authed_session)
    print(f"   {len(archivos)} archivos encontrados")

    total_borradas = 0
    for archivo in tqdm(archivos, desc="Procesando operadores"):
        borradas = limpiar_hoja_operador(gc, archivo["id"], archivo["name"],
                                         dnis_completados, args.dry_run)
        total_borradas += borradas
        logging.info(f"{archivo['name']}: {borradas} filas eliminadas")
        if not args.dry_run:
            time.sleep(2)

    modo = "SIMULACIÓN" if args.dry_run else "EJECUCIÓN REAL"
    resumen = f"=== {modo} FINALIZADA ===\nTotal filas eliminadas: {total_borradas}"
    print(resumen)
    logging.info(resumen)

if __name__ == "__main__":
    main()

