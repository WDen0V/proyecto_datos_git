#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje
# scripts/exportar_excel_a_sheets.py

import pandas as pd
import gspread
from gspread.exceptions import WorksheetNotFound

def main():
    gc = gspread.service_account(filename='config/creds.json')
    SPREADSHEET_ID = '11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ'
    SHEET_GID = 754547459

    # 1) Leer el Excel y reemplazar NaN por ''
    excel_path = '/home/hiddenroute/Escritorio/proyecto_datos/DATOS PON/datos.xlsx'
    df = pd.read_excel(excel_path, engine='openpyxl')
    df.fillna('', inplace=True)

    # 2) Abrir la hoja de Google Sheets
    spreadsheet = gc.open_by_key(SPREADSHEET_ID)
    try:
        worksheet = next(ws for ws in spreadsheet.worksheets() if ws.id == SHEET_GID)
    except StopIteration:
        raise WorksheetNotFound(f"No se encontró la hoja con GID {SHEET_GID}")

    # 3) Mapear DNI → fila
    rows = worksheet.get_all_values()[1:]  # saltamos encabezados
    dni_to_row = { str(row[1]).strip(): idx+2 for idx, row in enumerate(rows) }

    # 4) Definir mapeo de columnas
    mapeo = {
        'G': 3,  # Excel D
        'J': 4,  # Excel E
        'H': 5,  # Excel F
        'S': 6,  # Excel G
        'O': 7,  # Excel H
        'M': 8,  # Excel I
    }

    # 5) Preparar actualizaciones
    updates = []
    for _, fila in df.iterrows():
        dni = str(fila.iloc[1]).strip()
        if dni in dni_to_row:
            sheet_row = dni_to_row[dni]
            for col, idx_excel in mapeo.items():
                valor = fila.iloc[idx_excel]
                updates.append({
                    'range': f'{col}{sheet_row}',
                    'values': [[valor]]
                })

    # 6) Envío en bloque
    if updates:
        spreadsheet.values_batch_update({
            'valueInputOption': 'USER_ENTERED',
            'data': updates
        })
        print(f"✅ Se actualizaron {len(updates)} celdas.")
    else:
        print("⚠️ No se encontraron DNIs coincidentes para actualizar.")

if __name__ == '__main__':
    main()
