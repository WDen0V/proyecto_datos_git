import pandas as pd
from tkinter import Tk, filedialog
from fuzzywuzzy import fuzz
import jellyfish

# Crear una ventana para elegir el archivo CSV
root = Tk()
root.withdraw()  # Ocultar la ventana principal
file_path = filedialog.askopenfilename(title="Seleccionar archivo CSV", filetypes=[("CSV files", "*.csv")])

# Leer el archivo CSV
df = pd.read_csv(file_path)

# Filtrar filas donde la columna D contenga "matheu" o variantes similares
# Usamos una combinación de métodos fuzzy para una búsqueda más flexible
def is_similar_to_matheu(text):
    # Convertir a minúsculas y eliminar espacios en blanco al inicio y final
    text = str(text).strip().lower()
    # Verificar si el texto contiene "matheu" exactamente
    if "matheu" in text:
        return True
    # Verificar si el texto es similar usando el algoritmo de fuzzywuzzy
    if fuzz.ratio(text, "matheu") > 80:  # Umbral ajustable
        return True
    # Verificar si el texto es similar usando el algoritmo de jellyfish (distancia de Levenshtein)
    if jellyfish.levenshtein_distance(text, "matheu") < 3:  # Umbral ajustable
        return True
    return False

# Aplicar la función de filtrado
filtered_df = df[df.iloc[:, 3].apply(is_similar_to_matheu)]

# Guardar el DataFrame filtrado en un nuevo archivo CSV
output_file_path = filedialog.asksaveasfilename(title="Guardar archivo filtrado", defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
filtered_df.to_csv(output_file_path, index=False)

print(f"Archivo filtrado guardado en: {output_file_path}")
