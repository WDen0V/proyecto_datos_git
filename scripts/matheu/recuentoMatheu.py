#!/usr/bin/env python3
"""
analizar_matheu.py
------------------------------------------------------
Analiza un CSV seleccionable por el usuario (Tkinter) y genera:

1. Cuántas filas tienen “MATHEU” en la 7.ª columna.
2. Frecuencia de palabras en la 10.ª columna (solo esas filas).
3. Frecuencia de palabras en la 12.ª columna (solo esas filas).
4. Cuántas de esas filas tienen la 10.ª columna vacía.

Antes de los cálculos, las columnas 10 y 12 (NO la 7) se
normalizan: se convierten a minúsculas y se eliminan tildes/acentos.
------------------------------------------------------
Dependencias: pandas
"""

import tkinter as tk
from tkinter import filedialog, messagebox
from collections import Counter
import pandas as pd
import unicodedata
import re


# ------------------ Normalización ------------------ #
def normalizar(texto: str) -> str:
    """minúsculas + sin tildes + espacios colapsados"""
    texto = str(texto).lower().strip()
    # elimina acentos → “á” → “a”
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return texto


def extraer_palabras(cadena: str):
    """Devuelve lista de tokens alfanuméricos (sin puntuación)."""
    return re.findall(r"\b\w+\b", cadena)


# ------------------ Lógica principal ------------------ #
def procesar_csv():
    ruta = filedialog.askopenfilename(
        title="Selecciona un archivo CSV",
        filetypes=[("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")]
    )
    if not ruta:
        return

    try:
        df = pd.read_csv(ruta, encoding="utf-8", dtype=str)
    except Exception as e:
        messagebox.showerror("Error de lectura", f"No se pudo abrir el archivo:\n{e}")
        return

    if df.shape[1] < 12:
        messagebox.showerror("Error",
                             "El CSV debe contener al menos 12 columnas.")
        return

    # Limpieza básica de espacios
    df = df.apply(lambda col: col.str.strip() if col.dtype == "object" else col)

    # ------------------ Paso 1 ------------------ #
    col7 = df.iloc[:, 6].astype(str).str.strip()          # 7.ª columna original
    filtro_matheu = col7.str.upper() == "MATHEU"
    matheu_df = df[filtro_matheu]
    total_matheu = len(matheu_df)

    if total_matheu == 0:
        messagebox.showinfo("Resultado",
                            "No se encontraron filas con 'MATHEU' en la 7.ª columna.")
        return

    # Normalizamos columnas 10 y 12 (índices 9 y 11)
    col10 = matheu_df.iloc[:, 9].fillna("").map(normalizar)
    col12 = matheu_df.iloc[:, 11].fillna("").map(normalizar)

    # ------------------ Paso 5 ------------------ #
    vacios_col10 = (col10 == "").sum()

    # ------------------ Pasos 3-4 ------------------ #
    freq10, freq12 = Counter(), Counter()

    for celda in col10[col10 != ""]:
        freq10.update(extraer_palabras(celda))

    for celda in col12[col12 != ""]:
        freq12.update(extraer_palabras(celda))

    # ------------------ Presentación ------------------ #
    report_lines = [
        f"Total de registros de 'MATHEU': {total_matheu}",
        f"Datos sin trabajar: {vacios_col10}",
        "",
        "Contactados:"
    ]
    report_lines += [f"  {pal}: {cnt}" for pal, cnt in freq10.most_common()]
    report_lines += ["", "Apoya:"]
    report_lines += [f"  {pal}: {cnt}" for pal, cnt in freq12.most_common()]

    caja_resultados.config(state="normal")
    caja_resultados.delete(1.0, tk.END)
    caja_resultados.insert(tk.END, "\n".join(report_lines))
    caja_resultados.config(state="disabled")


# ------------------ UI Tkinter ------------------ #
ventana = tk.Tk()
ventana.title("Analizador CSV – MATHEU")

tk.Button(
    ventana,
    text="Seleccionar CSV y procesar",
    command=procesar_csv,
    padx=10, pady=6
).pack()

caja_resultados = tk.Text(ventana, width=100, height=35, wrap="word")
caja_resultados.pack(padx=10, pady=10)
caja_resultados.config(state="disabled")

ventana.mainloop()
