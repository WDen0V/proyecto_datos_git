import pandas as pd
import tkinter as tk
from tkinter import filedialog

# Crear una ventana de Tkinter
root = tk.Tk()
root.withdraw()  # Ocultar la ventana principal

# Solicitar al usuario que seleccione un archivo CSV
file_path = filedialog.askopenfilename(
    title="Seleccionar archivo CSV",
    filetypes=[("Archivos CSV", "*.csv")]
)

if file_path:
    # Leer el archivo CSV
    df = pd.read_csv(file_path)

    # Comprobar si hay al menos 12 columnas
    if len(df.columns) >= 12:
        # Filtrar los registros donde la columna L (índice 11) tenga cualquier variante de "SI" (mayúsculas/minúsculas)
        filtered_df = df[df.iloc[:, 11].str.lower() == "si"]
        
        # Exportar los datos filtrados a un nuevo CSV
        filtered_df.to_csv("resultado_columna_L_SI.csv", index=False)
        print("Exportación completada. Se han guardado los registros con 'SI' (variantes) en 'resultado_columna_L_SI.csv'.")
    else:
        print("El archivo CSV no tiene suficientes columnas.")
else:
    print("No se ha seleccionado ningún archivo.")
