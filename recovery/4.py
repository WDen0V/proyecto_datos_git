import os
import pandas as pd

def filter_data(input_file, output_file):
    # Leer el archivo Excel
    df = pd.read_excel(input_file)
    
    # Filtrar las filas que tienen datos en alguna de las columnas '¿SE ENTABLO CONTACTO?' o '¿APOYA?'
    filtered_df = df[(df['¿SE ENTABLO CONTACTO?'].notna()) | (df['¿APOYA?'].notna())]
    
    # Guardar el DataFrame filtrado en un nuevo archivo Excel
    filtered_df.to_excel(output_file, index=False)
    print(f"Archivo filtrado guardado en: {output_file}")

# Ejemplo de uso
input_file = "/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM/compilado_sin_duplicados.xlsx"
output_file = "/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM/compilado_filtrado.xlsx"
filter_data(input_file, output_file)
