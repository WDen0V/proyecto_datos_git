import os
import subprocess
import sys

# Lista de scripts core en orden lógico
scripts = [
    ("1. Recuento de efectivos", "1.efectivos.py"),
    ("2. Normalizado", "2.normalizado.py"),
    ("3. Recuento de contactados", "3.0.contactado?.py"),
    ("3.1 Revision JL", "3.1.revisionJL.py"),
    ("4. Porcentaje por localidad", "4.localidad.py"),
    ("5. Promedio por localidad", "5.promedio.py"),
    ("Salir", None)
]

def mostrar_menu():
    print("\n" + "="*40)
    print(" INTERFAZ DE EJECUCIÓN – RECUENTO ")
    print("="*40)
    print("0. Ejecutar TODO el flujo completo")
    for i, (nombre, _) in enumerate(scripts, 1):
        print(f"{i}. {nombre}")
    print("="*40)

def ejecutar_script(script_name):
    if script_name:
        # ruta = os.path.join("scripts", script_name)  # eliminamos "scripts"
        ruta = script_name  # directamente el nombre del script
        print(f"\n▶ Ejecutando {script_name}...\n")
        subprocess.run(["python3", ruta])
    else:
        print("Saliendo...")
        sys.exit()

def ejecutar_todo():
    print("\n🚀 Ejecutando TODO el flujo completo...\n")
    for nombre, script in scripts:
        if script:  # Evita "Salir"
            ejecutar_script(script)
    print("\n✅ Flujo completo ejecutado.\n")

def main():
    while True:
        mostrar_menu()
        try:
            opcion = int(input("Seleccioná una opción: "))
            if opcion == 0:
                ejecutar_todo()
            elif 1 <= opcion <= len(scripts):
                ejecutar_script(scripts[opcion - 1][1])
            else:
                print("Opción inválida.")
        except ValueError:
            print("Por favor, ingresá un número.")

if __name__ == "__main__":
    main()
