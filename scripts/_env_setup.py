"""Ajuste automático de rutas y carpetas generadas (GENERADO)"""
import sys, pathlib, os

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]   # …/scripts
PARENT       = PROJECT_ROOT.parent                           # raíz del proyecto

for p in (PROJECT_ROOT, PARENT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

# Garantizar carpetas de trabajo
DATA_DIR = PARENT / "data"
DB_DIR   = PARENT / "db"
DATA_DIR.mkdir(exist_ok=True)
DB_DIR.mkdir(exist_ok=True)

os.environ.setdefault("DATA_DIR", str(DATA_DIR))
os.environ.setdefault("DB_DIR",   str(DB_DIR))
