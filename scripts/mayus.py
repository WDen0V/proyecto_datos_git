import gspread
import pandas as pd
from google.oauth2.service_account import Credentials
from pathlib import Path
import numpy as np

# === CONFIGURACIÓN ===
SPREADSHEET_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
WORKSHEET_NAME = "BASE"
CREDS_PATH = Path(__file__).resolve().parents[1] / "config" / "creds.json"
# =====================

def auth_gspread(creds_path: Path) -> gspread.Client:
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    credentials = Credentials.from_service_account_file(creds_path, scopes=scopes)
    return gspread.authorize(credentials)

def transform_column_values(gc: gspread.Client):
    # Accede a la hoja de cálculo
    worksheet = gc.open_by_key(SPREADSHEET_ID).worksheet(WORKSHEET_NAME)
    
    # Obtiene todos los registros como un DataFrame de pandas
    df = pd.DataFrame(worksheet.get_all_records())
    
    if not df.empty:
        # Asumimos que la primera columna es la primera clave del DataFrame
        first_column = df.columns[0]
        
        # Manejo de valores NaN: reemplazamos NaN con una cadena vacía
        df[first_column] = df[first_column].fillna('').astype(str)
        
        # Transforma los valores: minúsculas y primera letra mayúscula
        df[first_column] = df[first_column].str.lower().str.title()
        
        # Convierte el DataFrame de vuelta a una lista de listas para actualizar la hoja
        updated_data = df.values.tolist()
        
        # Actualiza la hoja de cálculo (nuevo orden de argumentos)
        worksheet.update(range_name='A2', values=updated_data)  # Comienza desde la fila 2 (fila 1 es encabezado)
        print(f"Se han actualizado {len(updated_data)} filas en la columna '{first_column}'.")
    else:
        print("El DataFrame está vacío. No se realizaron actualizaciones.")

if __name__ == "__main__":
    gc = auth_gspread(CREDS_PATH)
    transform_column_values(gc)
