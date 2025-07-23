from _env_setup import *  # auto-blindaje
import pandas as pd

df = pd.read_csv("../data/base_BAUX.csv").head(1)
print("🧾 Primer registro:")
print(df.to_dict(orient="records")[0])
print("\n📌 Valor de campo 'DNI':", df.iloc[0].get("DNI", "NO ENCONTRADO"))