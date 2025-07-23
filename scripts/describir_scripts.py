#!/usr/bin/env python3
from _env_setup import *  # auto-blindaje
"""
describir_scripts.py – Informe detallado de cada .py en 'scripts/' (ignora env/).

Para cada archivo muestra:
• Ruta
• Primeras ~15 líneas del docstring (o cabecera de comentarios)
• Lista de funciones definidas (def ...)
Guarda todo en 'scripts_descripcion.txt'.
"""

import os, re, pathlib, textwrap, inspect, ast

BASE = pathlib.Path(__file__).parent
SRC  = BASE / "scripts"
OUT  = BASE / "scripts_descripcion.txt"

def extraer(path: pathlib.Path):
    texto = path.read_text(encoding="utf-8", errors="ignore")
    # Docstring
    doc = ""
    m = re.search(r'"""(.*?)"""', texto, re.S) or re.search(r"'''(.*?)'''", texto, re.S)
    if m:
        doc = m.group(1).strip()
    else:
        # Comentarios iniciales (# …) hasta línea en blanco
        lines = []
        for ln in texto.splitlines():
            if ln.startswith("#"):
                lines.append(ln.lstrip("# ").rstrip())
            elif ln.strip() == "":
                break
            else:
                break
        doc = "\n".join(lines)
    doc = "\n".join(doc.splitlines()[:15])  # recorta a 15 líneas

    # Funciones (def …)
    try:
        tree = ast.parse(texto)
        funcs = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    except SyntaxError:
        funcs = []

    return doc.strip(), funcs

def main():
    filas = []
    for root, _, files in os.walk(SRC):
        if "/env/" in root or "site-packages" in root:
            continue
        for f in sorted(files):
            if f.endswith(".py"):
                p = pathlib.Path(root) / f
                doc, funciones = extraer(p)
                rel = p.relative_to(BASE)
                filas.append((rel, doc, funciones))

    with OUT.open("w", encoding="utf-8") as fh:
        for rel, doc, funcs in filas:
            fh.write(f"{rel}\n")
            fh.write("-"*len(str(rel)) + "\n")
            fh.write(textwrap.indent(doc or "(sin docstring)", "  ") + "\n")
            fh.write("  Funciones: " + (", ".join(funcs) if funcs else "–") + "\n\n")

    print(f"Informe creado: {OUT}")
    print("Abre ese archivo para leer la descripción de cada script.")

if __name__ == "__main__":
    main()
