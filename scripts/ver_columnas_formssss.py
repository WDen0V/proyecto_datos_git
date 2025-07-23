from _env_setup import *  # auto-blindaje
from utils import conectar_gspread

BAUX_ID = "1Bw_aZtNDozGD9iRYzhTyg6_5rSLDBUk4Ahp5tq_lug0"
HOJA = "FORMSSSSS"

def mostrar_columnas():
    cliente = conectar_gspread()
    hoja = cliente.open_by_key(BAUX_ID).worksheet(HOJA)
    encabezado = hoja.row_values(1)
    print("🧾 Columnas encontradas en FORMSSSSS:")
    for i, col in enumerate(encabezado, start=1):
        print(f"{i:02d}. {col}")

if __name__ == "__main__":
    mostrar_columnas()
