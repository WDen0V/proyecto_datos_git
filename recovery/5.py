import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
import time
from tqdm import tqdm

def sync_data_with_google_sheets(input_file, creds_path, spreadsheet_id, sheet_name):
    try:
        # Leer el archivo Excel local
        df_excel = pd.read_excel(input_file)
        
        # Autenticar con Google Sheets
        scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        creds = Credentials.from_service_account_file(creds_path, scopes=scope)
        client = gspread.authorize(creds)
        
        # Abrir la hoja de cálculo de Google Sheets
        spreadsheet = client.open_by_key(spreadsheet_id)
        sheet = spreadsheet.worksheet(sheet_name)
        
        # Obtener todos los datos de la hoja de cálculo
        data = sheet.get_all_values()
        df_sheet = pd.DataFrame(data[1:], columns=data[0])
        
        # Mapeo de posiciones de columnas (Excel -> Google Sheets)
        column_map = {
            0: 0,   # A -> A (NOMBRE)
            1: 1,   # B -> B (DNI)
            2: 4,   # C -> E (TELÉFONO)
            3: 6,   # D -> G (LOCALIDAD)
            4: 9,   # E -> J (¿SE ENTABLO CONTACTO? -> ¿CONTACTADO?)
            5: 11,  # F -> L (¿APOYA?)
            6: 18,  # G -> S (OBSERVACIONES)
            7: 14,  # H -> O (FECHA LLAMADO -> ÚLTIMA FECHA)
            8: 12   # I -> M (CANTIDAD)
        }
        
        # Tamaño del lote de actualizaciones
        batch_size = 50
        updates_batch = []
        
        # Crear una barra de progreso con tqdm
        with tqdm(total=len(df_excel), desc='Sincronización') as pbar:
            # Actualizar la hoja de cálculo con reintentos y respaldo exponencial
            for index, row in df_excel.iterrows():
                dni = row.iloc[1]  # Posición B
                if pd.isna(dni):
                    pbar.update(1)
                    continue
                
                # Buscar fila en Google Sheets que coincida con DNI
                match_row = df_sheet[df_sheet[df_sheet.columns[1]] == str(dni)]
                if not match_row.empty:
                    match_index = match_row.index[0]
                    
                    # Verificar si la columna '¿CONTACTADO?' está vacía
                    if pd.isna(match_row.iloc[0, 9]) or match_row.iloc[0, 9].strip() == '':
                        # Preparar los valores a actualizar, reemplazando NaN con ''
                        updates = {
                            0: str(row.iloc[0]) if not pd.isna(row.iloc[0]) else '',
                            1: str(row.iloc[1]) if not pd.isna(row.iloc[1]) else '',
                            4: str(row.iloc[2]) if not pd.isna(row.iloc[2]) else '',
                            6: str(row.iloc[3]) if not pd.isna(row.iloc[3]) else '',
                            9: str(row.iloc[4]) if not pd.isna(row.iloc[4]) else '',
                            11: str(row.iloc[5]) if not pd.isna(row.iloc[5]) else '',
                            18: str(row.iloc[6]) if not pd.isna(row.iloc[6]) else '',
                            14: str(row.iloc[7]) if not pd.isna(row.iloc[7]) else '',
                            12: str(row.iloc[8]) if not pd.isna(row.iloc[8]) else ''
                        }
                        
                        # Crear una lista de actualizaciones por celda
                        row_updates = []
                        for col, value in updates.items():
                            row_updates.append({
                                'range': f"{chr(65 + col)}{match_index + 2}",
                                'values': [[value]]
                            })
                        
                        # Agregar las actualizaciones del lote
                        updates_batch.extend(row_updates)
                        
                        # Si alcanzamos el tamaño del lote, enviar las actualizaciones
                        if len(updates_batch) >= batch_size:
                            send_batch_updates(sheet, updates_batch)
                            updates_batch = []
                            # Agregar un pequeño retraso para evitar exceder la cuota
                            time.sleep(1)
                
                pbar.update(1)
        
        # Enviar las actualizaciones restantes
        if updates_batch:
            send_batch_updates(sheet, updates_batch)
        
        print("Sincronización completada.")
    
    except Exception as e:
        print(f"Ocurrió un error inesperado: {e}")

def send_batch_updates(sheet, updates_batch):
    retries = 5
    initial_backoff = 65  # Tiempo inicial de espera en segundos
    for attempt in range(retries):
        try:
            # Enviar todas las actualizaciones en un solo llamada a la API
            sheet.batch_update(updates_batch)
            break
        except gspread.exceptions.APIError as e:
            if e.response.status_code == 429:  # Cuota excedida
                sleep_time = initial_backoff * (2 ** attempt)
                print(f"Cuota excedida. Reintento {attempt + 1} en {sleep_time} segundos.")
                time.sleep(sleep_time)
            else:
                raise
    else:
        print(f"No se pudo enviar el lote de actualizaciones después de {retries} intentos.")

# Ejemplo de uso
input_file = "/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM/compilado_filtrado.xlsx"
creds_path = "/home/hiddenroute/Escritorio/proyecto_datos/config/creds.json"
spreadsheet_id = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
sheet_name = "BASE"
sync_data_with_google_sheets(input_file, creds_path, spreadsheet_id, sheet_name)
