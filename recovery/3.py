import os
import pandas as pd

def remove_duplicates_with_most_data(input_file, output_file):
    # Leer el archivo Excel
    df = pd.read_excel(input_file)
    
    # Función para determinar la fila con más datos (menos NaN)
    def most_data_row(group):
        return group.loc[group.isna().sum(axis=1).idxmin()]
    
    # Eliminar duplicados basándose en la columna 'DNI', dejando la fila con más datos
    df_unique = df.groupby('DNI').apply(most_data_row).reset_index(drop=True)
    
    # Guardar el DataFrame resultante en un nuevo archivo Excel
    df_unique.to_excel(output_file, index=False)
    print(f"Archivo procesado guardado en: {output_file}")

# Ejemplo de uso
input_file = "/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM/compilado.xlsx"
output_file = "/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM/compilado_sin_duplicados.xlsx"
remove_duplicates_with_most_data(input_file, output_file)
