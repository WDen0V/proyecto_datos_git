import pandas as pd
import tkinter as tk
from tkinter import ttk

# Ruta del archivo CSV
file_path = "/home/hiddenroute/Escritorio/data/base_A.csv"

# Leer el archivo CSV
df = pd.read_csv(file_path, low_memory=False)

# Variables globales para controlar la visualización
current_page = 0
rows_per_page = 10
filters = {}

def apply_filters():
    """Aplicar los filtros definidos por el usuario usando una máscara booleana."""
    global filtered_df
    mask = pd.Series(True, index=df.index)
    for col, var in filters.items():
        value = var.get()
        if value != "Todos":  # Si el valor no es "Todos", aplicar el filtro
            mask &= (df[col] == value)
    filtered_df = df[mask]
    update_treeview()

def create_filter_ui():
    """Crear la interfaz para los filtros con menús desplegables dispuestos horizontalmente."""
    for widget in filter_frame.winfo_children():
        widget.destroy()
    
    for i, column in enumerate(df.columns):
        # Label para la columna
        label = ttk.Label(filter_frame, text=column)
        label.grid(row=0, column=2*i, padx=5, pady=5)
        
        # Obtener valores únicos de la columna
        unique_values = ["Todos"] + df[column].unique().tolist()
        
        # Menú desplegable para la columna
        var = tk.StringVar(value="Todos")
        combobox = ttk.Combobox(filter_frame, textvariable=var, values=unique_values, width=20)
        combobox.grid(row=0, column=2*i + 1, padx=5, pady=5)
        
        # Guardar la variable para acceder a su valor
        filters[column] = var
        
        # Actualizar los filtros cuando se cambia la selección
        def on_change(event, col=column, v=var):
            filters[col] = v.get()
            apply_filters()
        
        combobox.bind("<<ComboboxSelected>>", on_change)

def update_rows_per_page():
    """Actualizar la cantidad de filas por página."""
    global rows_per_page
    rows_per_page = simpledialog.askinteger("Filas por página", "Ingrese la cantidad de filas por página:", minvalue=1)
    if rows_per_page is not None:
        update_treeview()

def navigate_page(direction):
    """Navegar entre páginas."""
    global current_page
    max_page = len(filtered_df) // rows_per_page
    if direction == "next":
        if current_page < max_page:
            current_page += 1
    elif direction == "previous":
        if current_page > 0:
            current_page -= 1
    update_treeview()

def update_treeview():
    """Actualizar el treeview con los datos filtrados y paginados."""
    # Limpiar el treeview
    for item in tree.get_children():
        tree.delete(item)

    # Obtener el rango de filas para la página actual
    start = current_page * rows_per_page
    end = start + rows_per_page

    # Insertar datos
    for index, row in filtered_df.iloc[start:end].iterrows():
        tree.insert("", "end", values=tuple(row))

    # Actualizar el título de la página
    max_page = len(filtered_df) // rows_per_page + 1
    page_label.config(text=f"Página {current_page + 1} de {max_page}")

# Crear la ventana principal
root = tk.Tk()
root.title("Dataframe con Filtros y Paginación")

# Crear un marco para los filtros
filter_frame = ttk.LabelFrame(root, text="Filtros")
filter_frame.pack(pady=10, padx=10, fill=tk.X)

# Crear el treeview
tree = ttk.Treeview(root)
tree.pack(pady=10, padx=10, fill=tk.BOTH, expand=True)

# Configurar las columnas del treeview
tree["columns"] = list(df.columns)
for col in df.columns:
    tree.heading(col, text=col)
    tree.column(col, width=100)

# Crear la interfaz de filtros
create_filter_ui()

# Botones
rows_per_page_button = tk.Button(root, text="Filas por Página", command=update_rows_per_page)
rows_per_page_button.pack(side=tk.LEFT, padx=5)

previous_button = tk.Button(root, text="Página Anterior", command=lambda: navigate_page("previous"))
previous_button.pack(side=tk.LEFT, padx=5)

next_button = tk.Button(root, text="Página Siguiente", command=lambda: navigate_page("next"))
next_button.pack(side=tk.LEFT, padx=5)

# Etiqueta de página
page_label = tk.Label(root, text="")
page_label.pack(pady=5)

# Inicializar el dataframe filtrado
filtered_df = df.copy()
update_treeview()

# Iniciar la aplicación
root.mainloop()
