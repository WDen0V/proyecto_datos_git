import os
import glob
import pandas as pd

def stack_excel_files(base_folder):
    # Obtener todas las carpetas con el prefijo OPERADOR_
    operator_folders = [d for d in os.listdir(base_folder) if d.startswith('OPERADOR_') and os.path.isdir(os.path.join(base_folder, d))]
    
    for folder in operator_folders:
        folder_path = os.path.join(base_folder, folder)
        # Obtener la lista de archivos Excel en la carpeta del operador
        excel_files = glob.glob(os.path.join(folder_path, '*.xlsx'))
        
        if not excel_files:
            print(f"No se encontraron archivos Excel en la carpeta {folder}.")
            continue
        
        # Leer cada archivo y almacenar los DataFrames en una lista
        dataframes = []
        for file in excel_files:
            df = pd.read_excel(file)
            # Eliminar columnas completamente vacías
            df = df.dropna(axis=1, how='all')
            dataframes.append(df)
        
        # Concatenar los DataFrames verticalmente
        combined_df = pd.concat(dataframes, ignore_index=True)
        
        # Definir el nombre del archivo de salida
        operator_name = folder.split('OPERADOR_')[-1]
        output_file = os.path.join(folder_path, f"{operator_name}_ultimate.xlsx")
        
        # Guardar el DataFrame combinado en un nuevo archivo Excel
        combined_df.to_excel(output_file, index=False)
        print(f"Archivo combinado guardado en: {output_file}")

# Ejemplo de uso
base_folder = "/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM"
stack_excel_files(base_folder)
