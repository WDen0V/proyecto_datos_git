from _env_setup import *  # auto-blindaje
import gspread
import os, pathlib
from google.oauth2.service_account import Credentials

# Ruta al archivo de credenciales
BASE_DIR = pathlib.Path(__file__).resolve().parent
CRED_PATH = os.getenv('GOOGLE_CREDS_JSON') or BASE_DIR.parent / 'config' / 'creds.json'

# Alcances necesarios
SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

def conectar_gspread():
    creds = Credentials.from_service_account_file(CRED_PATH, scopes=SCOPES)
    cliente = gspread.authorize(creds)
    return cliente

def listar_hojas_del_archivo(spreadsheet_id):
    cliente = conectar_gspread()
    archivo = cliente.open_by_key(spreadsheet_id)
    hojas = archivo.worksheets()
    print(f"Hojas encontradas en '{archivo.title}':")
    for hoja in hojas:
        print(f" - {hoja.title}")