#!/usr/bin/env python3
"""
frecuencia_siwh.py
---------------------------------
Cuenta la frecuencia de palabras en la columna L de las filas cuya
columna J contiene 'siwh' (sin distinguir mayúsculas/minúsculas) dentro
del documento “PILOTO BASE”.

Requisitos:
    pip install gspread google-auth pandas

Estructura de carpetas asumida:
    proyecto_datos/
    ├── config/creds.json        ← credenciales de cuenta de servicio
    └── scripts/frecuencia_siwh.py  ← este archivo
"""

import re
import collections
import gspread
import pandas as pd
from google.oauth2.service_account import Credentials
from pathlib import Path


# === CONFIGURA TUS PARÁMETROS AQUÍ =======================
SPREADSHEET_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"       # ⬅️  Reemplaza por el ID real
WORKSHEET_NAME = "BASE"                       # Hoja dentro del archivo
CREDS_PATH = Path(__file__).resolve().parents[1] / "config" / "creds.json"
# =========================================================


def auth_gspread(creds_path: Path) -> gspread.Client:
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    credentials = Credentials.from_service_account_file(creds_path, scopes=scopes)
    return gspread.authorize(credentials)


def obtener_dataframe(gc: gspread.Client, spreadsheet_id: str, worksheet_name: str) -> pd.DataFrame:
    sh = gc.open_by_key(spreadsheet_id)
    ws = sh.worksheet(worksheet_name)
    data = ws.get_all_values()   # Incluye encabezados
    df = pd.DataFrame(data[1:], columns=data[0])  # Salta fila de encabezados
    return df


def frecuencia_palabras(columna_L: pd.Series) -> collections.Counter:
    """
    Tokeniza cada celda convirtiendo a minúsculas y extrayendo palabras
    alfanuméricas (\w). Retorna un Counter con la frecuencia total.
    """
    patron = re.compile(r"\b\w+\b", flags=re.UNICODE)
    counter = collections.Counter()
    for texto in columna_L.dropna():
        tokens = patron.findall(str(texto).lower())
        counter.update(tokens)
    return counter


def main():
    print("→ Autenticando…")
    gc = auth_gspread(CREDS_PATH)

    print("→ Descargando datos de la hoja…")
    df = obtener_dataframe(gc, SPREADSHEET_ID, WORKSHEET_NAME)

    print("→ Filtrando filas con 'siwh' en columna J…")
    filtro = df["¿CONTACTADO?"].str.strip().str.lower() == "siwh"
    df_filtrado = df.loc[filtro]

    print(f"   Filas encontradas: {len(df_filtrado)}")

    print("→ Calculando frecuencia de palabras en columna L…")
    counter = frecuencia_palabras(df_filtrado["¿APOYA?"])

    print("\n=== Frecuencia de palabras (orden descendente) ===")
    for palabra, freq in counter.most_common():
        print(f"{palabra:<20} {freq}")


if __name__ == "__main__":
    main()

