import os
import glob
import pandas as pd

def compile_ultimate_files(base_folder, output_folder, output_file_name):
    # Obtener todas las carpetas con el prefijo OPERADOR_
    operator_folders = [d for d in os.listdir(base_folder) if d.startswith('OPERADOR_') and os.path.isdir(os.path.join(base_folder, d))]
    
    # Lista para almacenar los DataFrames de los archivos _ultimate.xlsx
    ultimate_dataframes = []
    
    for folder in operator_folders:
        folder_path = os.path.join(base_folder, folder)
        # Buscar el archivo _ultimate.xlsx en la carpeta
        ultimate_file = glob.glob(os.path.join(folder_path, '*_ultimate.xlsx'))
        
        if not ultimate_file:
            print(f"No se encontró el archivo _ultimate.xlsx en la carpeta {folder}.")
            continue
        
        # Leer el archivo _ultimate.xlsx
        df = pd.read_excel(ultimate_file[0])
        ultimate_dataframes.append(df)
    
    # Concatenar todos los DataFrames verticalmente
    compiled_df = pd.concat(ultimate_dataframes, ignore_index=True)
    
    # Definir la ruta de salida
    output_path = os.path.join(output_folder, output_file_name)
    
    # Guardar el DataFrame combinado en un nuevo archivo Excel
    compiled_df.to_excel(output_path, index=False)
    print(f"Archivo compilado guardado en: {output_path}")

# Ejemplo de uso
base_folder = "/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM"
output_folder = base_folder
output_file_name = "compilado.xlsx"
compile_ultimate_files(base_folder, output_folder, output_file_name)
