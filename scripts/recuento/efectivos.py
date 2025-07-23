#!/usr/bin/env python3
"""
Cuenta la frecuencia de palabras en la columna L de la hoja BASE
del Spreadsheet dado y guarda el resultado en un .txt.

Requisitos:
  pip install gspread google-auth
"""

import gspread
import unicodedata
import re
from collections import Counter
from pathlib import Path

# --- CONFIGURACIÓN ---
CREDENTIALS_FILE = Path(
    "/home/hiddenroute/Escritorio/proyecto_datos/config/creds.json"
)
SPREADSHEET_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
WORKSHEET_NAME = "BASE"
OUTPUT_FILE = Path(
    "/home/hiddenroute/Escritorio/proyecto_datos/outputs/frecuencias_columna_L.txt"
)

# --- AUTENTICACIÓN ---
gc = gspread.service_account(filename=CREDENTIALS_FILE)

# --- DESCARGA DE DATOS ---
ws = gc.open_by_key(SPREADSHEET_ID).worksheet(WORKSHEET_NAME)
data = ws.get_all_values()          # Lista de listas (filas completas)

# --- NORMALIZACIÓN Y CONTEO ---
def normalizar(texto: str) -> str:
    if not texto:
        return ""
    texto = texto.lower()
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^\w\s]", "", texto)         # quita signos
    texto = re.sub(r"\s+", " ", texto).strip()    # colapsa espacios
    return texto

# Columna L → índice 11 (0-based), omite encabezado
col_L = [row[11] if len(row) > 11 else "" for row in data[1:]]
col_norm = [normalizar(t) for t in col_L]

contador = Counter()
for texto in col_norm:
    contador.update(texto.split())

# --- SALIDA EN CONSOLA ---
print("Apoya:\n")
for palabra, freq in contador.most_common():
    print(f"{palabra}: {freq}")


# --- GUARDA RESULTADO EN ARCHIVO ---
OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)  # crea /outputs si falta
with OUTPUT_FILE.open("w", encoding="utf-8") as f:
    for palabra, freq in contador.most_common():
        f.write(f"{palabra}: {freq}\n")
    f.write(f"\nTipos de resultado: {len(contador)}\n")

print(f"\nArchivo generado en: {OUTPUT_FILE.resolve()}")

