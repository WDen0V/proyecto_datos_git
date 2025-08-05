import sys
import subprocess
from pathlib import Path

# Lista de scripts core en orden lógico
SCRIPTS = [
    ("1. Recuento de efectivos", "1.efectivos.py"),
    ("2. Normalizado", "2.normalizado.py"),
    ("3. Recuento de contactados", "3.0.contactado?.py"),
    ("3.1 Revision JL", "3.1.revisionJL.py"),
    ("4. Porcentaje por localidad", "4.localidad.py"),
    ("5. Promedio por localidad", "5.promedio.py"),
    ("Salir", None)
]

BASE_DIR = Path(__file__).resolve().parent
CANDIDATE_DIRS = [BASE_DIR, BASE_DIR / "scripts"]  # busca en ambos lugares

def mostrar_menu():
    print("\n" + "="*40)
    print(" INTERFAZ DE EJECUCIÓN – RECUENTO ")
    print("="*40)
    print("0. Ejecutar TODO el flujo completo")
    for i, (nombre, _) in enumerate(SCRIPTS, 1):
        print(f"{i}. {nombre}")
    print("="*40)

def resolver_ruta(script_name: str) -> Path | None:
    for d in CANDIDATE_DIRS:
        p = d / script_name
        if p.exists():
            return p
    return None

def ejecutar_script(script_name):
    if not script_name:
        print("Saliendo...")
        sys.exit(0)

    ruta = resolver_ruta(script_name)
    if not ruta:
        print("❌ No encontré el archivo:", script_name)
        print("   Busqué en:")
        for d in CANDIDATE_DIRS:
            print("  -", d)
        return

    print(f"\n▶ Ejecutando {ruta}...\n")
    try:
        subprocess.run([sys.executable, str(ruta)], check=True)
    except subprocess.CalledProcessError as e:
        print(f"💥 El script terminó con error (exit {e.returncode}).")

def ejecutar_todo():
    print("\n🚀 Ejecutando TODO el flujo completo...\n")
    for nombre, script in SCRIPTS:
        if script:  # evita "Salir"
            ejecutar_script(script)
    print("\n✅ Flujo completo ejecutado.\n")

def main():
    try:
        while True:
            mostrar_menu()
            try:
                opcion = int(input("Seleccioná una opción: "))
                if opcion == 0:
                    ejecutar_todo()
                elif 1 <= opcion <= len(SCRIPTS):
                    ejecutar_script(SCRIPTS[opcion - 1][1])
                else:
                    print("Opción inválida.")
            except ValueError:
                print("Por favor, ingresá un número.")
    except KeyboardInterrupt:
        print("\nInterrumpido por el usuario.")

if __name__ == "__main__":
    main()

