from _env_setup import *  # auto-blindaje
import pandas as pd
from utils import conectar_gspread

# ID del archivo A
SPREADSHEET_ID = '11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ'

def descargar_base():
    cliente = conectar_gspread()
    hoja = cliente.open_by_key(SPREADSHEET_ID).worksheet("BASE")
    datos = hoja.get_all_records()
    
    df = pd.DataFrame(datos)
    df.to_csv("../data/base_A.csv", index=False)
    print("✅ Hoja 'BASE' descargada y guardada en data/base_A.csv")

if __name__ == "__main__":
    descargar_base()