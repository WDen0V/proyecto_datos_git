from _env_setup import *  # auto-blindaje
import pandas as pd
from utils import conectar_gspread
from datetime import datetime
import os

# Configuración
BAUX_ID = "1Bw_aZtNDozGD9iRYzhTyg6_5rSLDBUk4Ahp5tq_lug0"
HOJA_FORMSSSSS = "FORMSSSSS"
BASE_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
HOJA_BASE = "BASE"
CSV_BAUX_PATH = "../data/base_BAUX.csv"

def limpiar_baux():
    cliente = conectar_gspread()

    hoja_forms = cliente.open_by_key(BAUX_ID).worksheet(HOJA_FORMSSSSS)
    hoja_base = cliente.open_by_key(BASE_ID).worksheet(HOJA_BASE)

    # Leer hoja BASE (A)
    datos_base = hoja_base.get_all_values()
    col_dni_base = 1  # Columna B
    col_estado_base = 16  # Columna Q

    dnis_cargados = set()
    for fila in datos_base[1:]:
        if len(fila) > col_estado_base:
            estado = fila[col_estado_base].strip().upper()
            if estado == "CARGADO":
                dni = str(fila[col_dni_base]).strip()
                dnis_cargados.add(dni)

    print(f"✔ DNIs marcados como 'CARGADO' en BASE: {len(dnis_cargados)}")

    # === LIMPIAR base_BAUX.csv ===
    df_baux = pd.read_csv(CSV_BAUX_PATH).fillna("")
    df_baux["DNI"] = df_baux["DNI"].astype(str).str.strip()

    df_eliminados = df_baux[df_baux["DNI"].isin(dnis_cargados)].copy()
    df_baux_filtrado = df_baux[~df_baux["DNI"].isin(dnis_cargados)].copy()
    df_baux_filtrado.to_csv(CSV_BAUX_PATH, index=False)

    print(f"✔ Registros eliminados de base_BAUX.csv: {len(df_eliminados)}")

    # === LIMPIAR hoja FORMSSSSS ===
    data_forms = hoja_forms.get_all_values()
    header = data_forms[0]
    filas = data_forms[1:]
    col_dni_forms = header.index("Documento")

    nuevas_filas = [fila for fila in filas if len(fila) > col_dni_forms and str(fila[col_dni_forms]).strip() not in dnis_cargados]

    # Borrar solo filas de datos (desde la fila 2 en adelante)
    if len(filas) > 0:
        hoja_forms.batch_clear([f"A2:Z{len(filas)+1}"])

    if nuevas_filas:
        hoja_forms.append_rows(nuevas_filas)

    print(f"✔ Registros eliminados de hoja FORMSSSSS: {len(filas) - len(nuevas_filas)}")

    # Guardar backup de eliminados
    os.makedirs("../outputs", exist_ok=True)
    fecha = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    out_path = f"../outputs/eliminados_baux_{fecha}.csv"
    df_eliminados.to_csv(out_path, index=False, encoding="utf-8-sig")

    print(f"\n📄 Backup de eliminados guardado en: {out_path}")

if __name__ == "__main__":
    limpiar_baux()

