from _env_setup import *  # auto-blindaje
import pandas as pd

df = pd.read_csv("../data/base_BAUX.csv")
print("🧾 Columnas en base_BAUX.csv:")
for i, col in enumerate(df.columns, start=1):
    print(f"{i:02d}. {col}")