from _env_setup import *  # auto-blindaje
import pandas as pd
from datetime import datetime
import os
from utils import conectar_gspread
from gspread import Cell


# Configuración
BAUX_ID = "1Bw_aZtNDozGD9iRYzhTyg6_5rSLDBUk4Ahp5tq_lug0"
HOJA_FORMSSSSS = "FORMSSSSS"
BASE_ID = "11S9kDRJ_vWrZaJKil5IoYcrAuB66uDRbvVWj2WhYEmQ"
HOJA_BASE = "BASE"
CSV_BAUX_PATH = "../data/base_BAUX.csv"
LOG_DIR = "../logs"

def sincronizar_estado():
    cliente = conectar_gspread()

    hoja_forms = cliente.open_by_key(BAUX_ID).worksheet(HOJA_FORMSSSSS)
    hoja_base = cliente.open_by_key(BASE_ID).worksheet(HOJA_BASE)

    # Leer FORMSSSSS
    data_forms = hoja_forms.get_all_values()
    header_forms = data_forms[0]
    filas_forms = data_forms[1:]
    col_dni = header_forms.index("Documento")
    col_forms = header_forms.index("FORMS")

    # Obtener DNIs con FORMS = TRUE
    dnis_cargados = []
    for fila in filas_forms:
        if len(fila) > col_forms and fila[col_forms].strip().upper() == "TRUE":
            dni = fila[col_dni].strip()
            if dni:
                dnis_cargados.append(dni)

    # Actualizar base_BAUX.csv
    df = pd.read_csv(CSV_BAUX_PATH).fillna("")
    df_dnis = df["DNI"].astype(str).tolist()

    modificados_csv = 0
    for dni in dnis_cargados:
        if dni in df_dnis:
            i = df[df["DNI"].astype(str) == dni].index[0]
            if df.at[i, "CARGADO FORMS"] != "CARGADO":
                df.at[i, "CARGADO FORMS"] = "CARGADO"
                modificados_csv += 1
    df.to_csv(CSV_BAUX_PATH, index=False)

    # Leer hoja BASE completa
    valores_base = hoja_base.get_all_values()
    header_base = valores_base[0]
    filas_base = valores_base[1:]
    col_dni_base = 1  # Columna B (índice base 0 = 1)
    col_estado_base = 16  # Columna Q (índice base 0 = 16)

    modificados_base = 0
    celdas_a_modificar = []
    for i, fila in enumerate(filas_base):
        if len(fila) > col_dni_base:
            dni = fila[col_dni_base].strip()
            estado_actual = fila[col_estado_base].strip().upper() if len(fila) > col_estado_base else ""
            if dni in dnis_cargados and estado_actual != "CARGADO":
                celdas_a_modificar.append(Cell(row=i + 2, col=col_estado_base + 1, value="CARGADO"))
                modificados_base += 1

    if celdas_a_modificar:
        hoja_base.update_cells(celdas_a_modificar)

    # Guardar log
    fecha_hora = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    os.makedirs(LOG_DIR, exist_ok=True)
    log_path = os.path.join(LOG_DIR, f"sincronizar_estado_{fecha_hora}.txt")

    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"=== SINCRONIZACIÓN COMPLETA ===\n")
        f.write(f"🗓️  Fecha: {fecha_hora}\n")
        f.write(f"✔ DNIs cargados detectados: {len(dnis_cargados)}\n")
        f.write(f"✔ Modificados en base_BAUX.csv: {modificados_csv}\n")
        f.write(f"✔ Modificados en hoja BASE: {modificados_base}\n")

    print(f"\n✅ Sincronización completada.\n📄 Log: {log_path}")

if __name__ == "__main__":
    sincronizar_estado()
