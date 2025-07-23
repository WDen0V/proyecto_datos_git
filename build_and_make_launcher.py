#!/usr/bin/env python3
"""
build_and_make_launcher.py
──────────────────────────
1. Compila en modo one-file cada copia_core_*.py (scripts/) con PyInstaller.
2. Crea un launcher interactivo (launcher.py) dentro de ~/Escritorio/STANDALONE
   para ejecutarlos y ver su salida.

Ejecuta:
    python3 build_and_make_launcher.py
Luego:
    python3 ~/Escritorio/STANDALONE/launcher.py
"""

import subprocess, pathlib, shutil, os, sys, textwrap

HOME        = pathlib.Path.home()
DESKTOP_DIR = HOME / "Escritorio"
STANDALONE  = DESKTOP_DIR / "STANDALONE"
PROJECT     = pathlib.Path(__file__).parent.resolve()
SCRIPTS_DIR = PROJECT / "scripts"
BUILD_DIR   = PROJECT / "build_standalone"

# ── 1. Compilar binarios ─────────────────────────────────────────────
STANDALONE.mkdir(parents=True, exist_ok=True)
py_files = sorted(SCRIPTS_DIR.glob("copia_core_*.py"))
if not py_files:
    sys.exit("No hay copia_core_*.py en scripts/")

for py in py_files:
    name = py.stem.replace("copia_core_", "")
    print(f"🔧 PyInstaller → {name}")
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--onefile",
        "--name", name,
        "--distpath", str(STANDALONE),
        "--workpath", str(BUILD_DIR / name / "build"),
        "--specpath", str(BUILD_DIR / name / "spec"),
        str(py),
    ]
    creds = PROJECT / "config" / "creds.json"
    if creds.exists():
        sep = ';' if os.name == 'nt' else ':'
        cmd += ["--add-data", f"{creds}{sep}config"]
    subprocess.check_call(cmd)

# copiar creds.json externo
if (PROJECT / "config" / "creds.json").exists():
    shutil.copy2(PROJECT / "config" / "creds.json", STANDALONE / "creds.json")

print("✅ Binarios listos en", STANDALONE)

# ── 2. Crear launcher interactivo ────────────────────────────────────
LAUNCHER = STANDALONE / "launcher.py"
menu_code = textwrap.dedent(f"""\
    #!/usr/bin/env python3
    \"\"\"Launcher interactivo para binarios stand-alone.\"\"\"
    import subprocess, pathlib, os, sys, shutil, textwrap
    from InquirerPy import inquirer

    STAND_DIR = pathlib.Path(__file__).parent
    bins = sorted([f for f in STAND_DIR.iterdir() if f.is_file() and os.access(f, os.X_OK) and f.name not in ('launcher', 'launcher.py')])
    if not bins:
        sys.exit("No hay binarios en " + str(STAND_DIR))

    choices = [f.name for f in bins] + ["Salir"]
    sel = inquirer.select(message="Elige un programa:", choices=choices, cycle=True).execute()
    if sel == "Salir":
        sys.exit(0)

    prog = STAND_DIR / sel
    print("\\n>>> Ejecutando:", prog, "\\n")
    try:
        subprocess.run([str(prog)], check=True)
    except subprocess.CalledProcessError as e:
        print("\\n❗ Programa terminó con código", e.returncode)
    input("\\nPresiona ENTER para cerrar…")
    """)
LAUNCHER.write_text(menu_code, encoding="utf-8")
LAUNCHER.chmod(0o755)

print("🚀 Launcher creado:", LAUNCHER)
print("Ejecuta con:\n  python3", LAUNCHER)

