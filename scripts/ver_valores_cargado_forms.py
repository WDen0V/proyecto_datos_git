from _env_setup import *  # auto-blindaje
import pandas as pd

df = pd.read_csv("../data/base_A.csv")  # o base_BAUX.csv si preferís

columna = "CARGADO FORMS"

if columna not in df.columns:
    print(f"❌ La columna '{columna}' no existe en el archivo.")
else:
    valores = df[columna].fillna("").str.upper().str.strip().unique()
    print(f"🧾 Valores únicos encontrados en '{columna}':\n")
    for val in valores:
        print(f"- {val if val else '[VACÍO]'}")