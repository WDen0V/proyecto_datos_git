#!/usr/bin/env python3
"""
build_menu_standalone.py
────────────────────────
Compila:
  • cada copia_core_*.py  →  binario one-file
  • un script MENU        →  binario one-file con interfaz InquirerPy

Todos los ejecutables terminan en ~/Escritorio/STANDALONE.
"""

import subprocess, pathlib, shutil, os, textwrap, sys

ROOT   = pathlib.Path(__file__).parent.resolve()
SRC    = ROOT / "scripts"
DEST   = pathlib.Path.home() / "Escritorio" / "STANDALONE"
BUILD  = ROOT / "build_menu"

DEST.mkdir(parents=True, exist_ok=True)

# --- 1. Generar MENU.py dinámicamente ---------------------------------
menu_code = textwrap.dedent("""\
    #!/usr/bin/env python3
    import pathlib, os, subprocess, sys
    from InquirerPy import inquirer

    HERE = pathlib.Path(__file__).parent
    bins = [b for b in HERE.iterdir() if b.is_file() and os.access(b, os.X_OK) and b.name not in {'MENU', 'MENU.exe'}]
    if not bins:
        sys.exit("No hay ejecutables en la carpeta.")

    choice = inquirer.select(
        message="=== MENU STAND-ALONE ===",
        choices=[b.name for b in bins] + ["Salir"],
        cycle=True,
    ).execute()

    if choice == "Salir":
        sys.exit(0)

    print("\\n>>> Ejecutando", choice, "\\n")
    subprocess.run([str(HERE / choice)])
    input("\\n[ENTER] para volver al menú…")
    """)
MENU_PY = ROOT / "MENU.py"
MENU_PY.write_text(menu_code, encoding="utf-8")

# --- 2. Compilar cada copia_core_*.py ---------------------------------
scripts = sorted(SRC.glob("copia_core_*.py"))
if not scripts:
    sys.exit("❗ No hay copia_core_*.py en scripts/")

for py in scripts:
    name = py.stem.replace("copia_core_", "")
    print("🔧 PyInstaller:", name)
    subprocess.check_call([
        "pyinstaller", "--noconfirm", "--onefile",
        "--name", name,
        "--distpath", str(DEST),
        "--workpath", str(BUILD / name / "build"),
        "--specpath", str(BUILD / name / "spec"),
        str(py),
    ])

# --- 3. Compilar MENU --------------------------------------------------
print("🔧 PyInstaller: MENU")
subprocess.check_call([
    "pyinstaller", "--noconfirm", "--onefile",
    "--name", "MENU",
    "--distpath", str(DEST),
    "--workpath", str(BUILD / "MENU" / "build"),
    "--specpath", str(BUILD / "MENU" / "spec"),
    str(MENU_PY),
])
MENU_PY.unlink()  # eliminar fuente temporal

print("\\n✅ Todo listo en:", DEST)
print("Lanza con:\n  " + str(DEST / 'MENU'))

