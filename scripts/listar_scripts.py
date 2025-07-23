#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje
"""
listar_scripts.py  –  Recorre todas las subcarpetas dentro de 'scripts/'
y genera un listado con:
• nombre del archivo
• primera línea sin '#!' (shebang)
• primer docstring o comentario descriptivo
El resultado se guarda en 'scripts_inventory.txt' y también se muestra
en pantalla.
"""

import os, re, textwrap, pathlib

BASE = pathlib.Path(__file__).parent / "scripts"   # carpeta scripts/
INVENTARIO = pathlib.Path(__file__).parent / "scripts_inventory.txt"

def info_basica(path):
    """Devuelve (primera_linea, docstring/resumen) de un .py."""
    primera, resumen = "", ""
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    # 1) primera línea útil (no vacía, no shebang)
    for line in lines:
        if line.startswith("#!"):
            continue
        if line.strip():
            primera = line.strip()
            break

    # 2) docstring triple comillas o comentario de cabecera
    joined = "".join(lines)
    match = re.search(r'"""(.*?)"""', joined, re.S) or re.search(r"'''(.*?)'''", joined, re.S)
    if match:
        resumen = match.group(1).strip().split("\n")[0]
    else:
        # busca comentario largo al principio
        comentarios = [l.strip("# ").rstrip() for l in lines[:10] if l.lstrip().startswith("#")]
        resumen = comentarios[0] if comentarios else ""

    return primera, resumen

def recorrer():
    filas = []
    for dirpath, _, filenames in os.walk(BASE):
        for fn in sorted(filenames):
            if fn.endswith(".py"):
                ruta = pathlib.Path(dirpath) / fn
                primera, resumen = info_basica(ruta)
                rel = ruta.relative_to(BASE.parent)  # muestra scripts/...
                filas.append((str(rel), primera, resumen))
    return filas

def guardar(filas):
    with open(INVENTARIO, "w", encoding="utf-8") as f:
        for rel, primera, resumen in filas:
            f.write(f"{rel}\n")
            f.write(f"  ↳ {primera}\n")
            if resumen:
                f.write(f"  ↳ {resumen}\n")
            f.write("\n")

if __name__ == "__main__":
    resultado = recorrer()
    guardar(resultado)
    print("\nINVENTARIO DE SCRIPTS\n" + "="*25)
    for rel, primera, resumen in resultado:
        print(f"{rel}\n  ↳ {primera}")
        if resumen:
            print(f"  ↳ {textwrap.shorten(resumen, 90)}")
        print()
    print(f"📄 Archivo con el inventario completo: {INVENTARIO}")
