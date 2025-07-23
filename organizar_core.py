#!/usr/bin/env python3
"""
organizar_core.py – Copia los scripts esenciales a scripts/core/
y utils.py a scripts/utils/. Los originales NO se mueven ni se borran.
"""

import shutil, pathlib, datetime

PROY = pathlib.Path(__file__).parent
SRC  = PROY / "scripts"
DST_CORE  = SRC / "core"
DST_UTILS = SRC / "utils"
DST_CORE.mkdir(exist_ok=True)
DST_UTILS.mkdir(exist_ok=True)

CORE_FILES = {
    # origen                         destino (mismo nombre salvo convertir C1)
    "descargar.py"                : "descargar.py",
    "procesar.py"                 : "procesar.py",
    "sincronizar_estado.py"       : "sincronizar_estado.py",
    "distribuir.py"               : "distribuir.py",
    "consolidar_masivo.py"        : "consolidar_masivo.py",
    "subir_lote.py"               : "subir_lote.py",      # C1, renombrado
    "quick_audit.py"              : "quick_audit.py",
    "limpiar_operadores.py"       : "limpiar_operadores.py",
    "limpiar_baux.py"             : "limpiar_baux.py",
}

UTIL_FILES = ["utils.py"]

copiados = []
for orig, dest in CORE_FILES.items():
    src = SRC / orig
    if src.exists():
        shutil.copy2(src, DST_CORE / dest)
        copiados.append(dest)
    else:
        print(f"⚠️  {orig} no encontrado; comprueba nombre.")

for uf in UTIL_FILES:
    su = SRC / uf
    if su.exists():
        shutil.copy2(su, DST_UTILS / uf)

stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
print(f"\n[{stamp}] Copiados a scripts/core/:")
for c in copiados:
    print("  •", c)
print("✅ Listo. Tus originales siguen intactos.\n")

