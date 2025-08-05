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

    # Comprobar si hay al menos 4 columnas (para que exista la columna D)
    if len(df.columns) >= 4:
        # Filtrar los registros donde la columna D (índice 3) tenga algún dato (no esté vacía)
        filtered_df = df[df.iloc[:, 3].notna()]
        
        # Exportar los datos filtrados a un nuevo CSV
        filtered_df.to_csv("resultado_columna_D_con_datos.csv", index=False)
        print("Exportación completada. Se han guardado los registros con datos en la columna D en 'resultado_columna_D_con_datos.csv'.")
    else:
        print("El archivo CSV no tiene suficientes columnas.")
else:
    print("No se ha seleccionado ningún archivo.")
