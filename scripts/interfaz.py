import os
import subprocess
import sys

# Lista de scripts core en orden lógico
scripts = [
    ("1. Descargar hojas (descargar.py)", "descargar.py"),
    ("2. Procesar datos (procesar.py)", "procesar.py"),
    ("3. Distribuir a operadores (distribuir.py)", "distribuir.py"),
    ("4. Consolidar operadores → base (consolidar_masivo_blindado_observaciones.py)", "consolidar_masivo_blindado_observaciones.py"),
    ("5. Limpiar hojas de operadores (limpiar_operadores.py)", "limpiar_operadores.py"),
    ("6. Subir lote a BAUX (subir_lote.py)", "subir_lote.py"),
    ("7. Sincronizar estado FORMS (sincronizar_estado.py)", "sincronizar_estado.py"),
    ("8. Limpiar BAUX (limpiar_baux.py)", "limpiar_baux.py"),
    ("9. Quick audit / control (quick_audit.py)", "quick_audit.py"),
    ("10. Eliminar duplicados de forms(eliminar_duplicados_forms.py)", "eliminar_duplicados_forms.py"),
    ("11. Eliminar duplicados de noai(eliminar_duplicados_noai.py)", "eliminar_duplicados_noai.py"),
    ("Salir", None)
]

def mostrar_menu():
    print("\n" + "="*40)
    print(" INTERFAZ DE EJECUCIÓN – PROYECTO DATOS ")
    print("="*40)
    print("0. Ejecutar TODO el flujo completo")
    for i, (nombre, _) in enumerate(scripts, 1):
        print(f"{i}. {nombre}")
    print("="*40)

def ejecutar_script(script_name):
    if script_name:
        ruta = os.path.join("scripts", script_name)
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

