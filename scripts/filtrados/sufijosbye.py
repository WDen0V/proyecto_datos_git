import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox

def process_csv():
    file_path = file_entry.get()
    
    try:
        # Read the CSV file, check if it has headers
        if has_headers.get():
            df = pd.read_csv(file_path)
            # Process the second column (index 1)
            df.iloc[:, 1] = df.iloc[:, 1].astype(str).str.replace(r'\.0$', '', regex=True)
        else:
            df = pd.read_csv(file_path, header=None)
            # Process the second column (index 1)
            df.iloc[:, 1] = df.iloc[:, 1].astype(str).str.replace(r'\.0$', '', regex=True)
        
        # Save the modified DataFrame
        df.to_csv('processed_file.csv', index=False)
        messagebox.showinfo("Success", "File processed successfully!")
    
    except Exception as e:
        messagebox.showerror("Error", f"An error occurred: {str(e)}")

root = tk.Tk()
root.title("CSV Processor")

# File selection
tk.Label(root, text="Select a CSV file:").pack(pady=10)
file_entry = tk.Entry(root, width=50)
file_entry.pack()

def select_file():
    file_path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
    if file_path:
        file_entry.delete(0, tk.END)
        file_entry.insert(0, file_path)

tk.Button(root, text="Browse", command=select_file).pack(pady=5)

# Header checkbox
has_headers = tk.BooleanVar(value=False)
tk.Checkbutton(root, text="File has headers", variable=has_headers).pack(pady=5)

# Process button
tk.Button(root, text="Process File", command=process_csv).pack(pady=10)

root.mainloop()
