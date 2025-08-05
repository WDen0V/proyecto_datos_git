import pandas as pd
from tkinter import Tk, filedialog

# Crear una ventana para elegir el archivo CSV
root = Tk()
root.withdraw()  # Ocultar la ventana principal
file_path = filedialog.askopenfilename(title="Seleccionar archivo CSV", filetypes=[("CSV files", "*.csv")])

# Leer el archivo CSV
df = pd.read_csv(file_path)

# Filtrar filas donde la columna J esté vacía
# Ten en cuenta que pandas podría interpretar valores vacíos como NaN
filtered_df = df[df.iloc[:, 9].isna()]  # 9 es el índice de la columna J (0-based)

# Guardar el DataFrame filtrado en un nuevo archivo CSV
output_file_path = filedialog.asksaveasfilename(title="Guardar archivo filtrado", defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
filtered_df.to_csv(output_file_path, index=False)

print(f"Archivo filtrado guardado en: {output_file_path}")
