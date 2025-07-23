#!/usr/bin/env python3
"""
build_to_desktop.py  (versión corregida)
────────────────────────────────────────
Compila en modo “one-file” todos los scripts que comienzan con
copia_core_  dentro de  scripts/   (NO scripts/core/)
y deja los ejecutables en  ~/Escritorio/STANDALONE.
"""

import subprocess, pathlib, shutil, os, sys

HOME        = pathlib.Path.home()
DESKTOP     = HOME / "Escritorio"
TARGET_DIR  = DESKTOP / "STANDALONE"
PROJECT     = pathlib.Path(__file__).parent.resolve()
SRC_DIR     = PROJECT / "scripts"            # <── aquí buscamos ahora
BUILD_ROOT  = PROJECT / "build_standalone"

# 1) carpeta destino
TARGET_DIR.mkdir(parents=True, exist_ok=True)
print("📁 Carpeta destino:", TARGET_DIR)

# 2) scripts fuente
scripts = sorted(SRC_DIR.glob("copia_core_*.py"))
if not scripts:
    sys.exit("No hay archivos copia_core_*.py en scripts/")

for script in scripts:
    name = script.stem.replace("copia_core_", "")
    print(f"🔧 Compilando {script.name} → {name}")
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--onefile",
        "--name", name,
        "--distpath", str(TARGET_DIR),
        "--workpath", str(BUILD_ROOT / name / "build"),
        "--specpath", str(BUILD_ROOT / name / "spec"),
        str(script),
    ]
    # incluir creds.json (opcional)
    creds = PROJECT / "config" / "creds.json"
    if creds.exists():
        sep = ';' if os.name == 'nt' else ':'
        cmd.extend(["--add-data", f"{creds}{sep}config"])
    subprocess.check_call(cmd)

# 3) copiar creds.json a STANDALONE (externo)
if creds.exists():
    shutil.copy2(creds, TARGET_DIR / "creds.json")

print("\n✅ Ejecutables independientes disponibles en:", TARGET_DIR)

