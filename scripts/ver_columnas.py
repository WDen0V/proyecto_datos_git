from _env_setup import *  # auto-blindaje
import sqlite3
import pandas as pd

conn = sqlite3.connect("../db/datos_local.db")
df = pd.read_sql_query("SELECT * FROM base_a", conn)
print(df.columns.tolist())
conn.close()