#!/usr/bin/env python3
# eliminar_duplicados_formssss.py
#
# Quita de “FORMSSSSS” las filas cuyo DNI ya exista en “NO ai”
#    –o, si el DNI está vacío, cuya “firma alternativa” coincida–
# y vuelve a dejar la hoja limpia con un solo update masivo.
#
# Firma alternativa = (Nombre, Celular, Postura)  ⇒  columnas A-C-D.
#
# Reintenta de forma exponencial si aparece un error de cuota (429/503).

import time
import gspread
from google.oauth2.service_account import Credentials

# --- Autenticación moderna --------------------------------------------------
SCOPE = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

creds = Credentials.from_service_account_file("config/creds.json", scopes=SCOPE)
client = gspread.authorize(creds)

# --- Abrir archivo y hojas ---------------------------------------------------
SPREAD_ID = "1Bw_aZtNDozGD9iRYzhTyg6_5rSLDBUk4Ahp5tq_lug0"
ws_form = client.open_by_key(SPREAD_ID).worksheet("FORMSSSSS")
ws_noai = client.open_by_key(SPREAD_ID).worksheet("NO ai")

# --- Leer datos --------------------------------------------------------------
values_form = ws_form.get_all_values()
values_noai = ws_noai.get_all_values()

headers_form = values_form[0]                # fila 1 (no se toca)
rows_form = values_form[1:]                  # datos reales
rows_noai = values_noai[1:] if values_noai else []

# --- Utilidades --------------------------------------------------------------
def firma_alternativa(row: list[str]) -> tuple[str, str, str]:
    """Devuelve (NOMBRE, CELULAR, POSTURA) normalizados; usa "" si falta algo."""
    nombre = row[0].strip().upper() if len(row) > 0 else ""
    celular = row[2].strip().upper() if len(row) > 2 else ""
    postura = row[3].strip().upper() if len(row) > 3 else ""
    return (nombre, celular, postura)

# --- Conjuntos de referencia de “NO ai” -------------------------------------
dnis_noai = {r[1].strip() for r in rows_noai if len(r) > 1 and r[1].strip()}
firmas_noai = {
    firma_alternativa(r) for r in rows_noai if len(r) > 3 and not r[1].strip()
}

# --- Filtrar filas de FORMSSSSS ---------------------------------------------
filas_conservar = []
filas_eliminadas = 0

for row in rows_form:
    # Filas muy cortas → no arriesgamos, se conservan
    if len(row) < 4:
        filas_conservar.append(row)
        continue

    dni = row[1].strip()
    firma = firma_alternativa(row)

    if dni in dnis_noai or (not dni and firma in firmas_noai):
        filas_eliminadas += 1
    else:
        filas_conservar.append(row)

# --- Preparar valores finales (encabezado + filas buenas) --------------------
valores_finales = [headers_form] + filas_conservar

# --- Función de reintentos simples ------------------------------------------
def retry(callable_, *args, max_retries=5, **kwargs):
    """Ejecuta callable_(*args, **kwargs) con back-off exponencial en cuotas."""
    delay = 2
    for intento in range(1, max_retries + 1):
        try:
            return callable_(*args, **kwargs)
        except Exception as e:
            mensaje = str(e).lower()
            if "rate limit" in mensaje or "quota" in mensaje or "user-rate" in mensaje:
                print(f"⏳  Límite de escritura alcanzado — reintento {intento}/{max_retries} en {delay}s…")
                time.sleep(delay)
                delay *= 2
            else:
                raise  # otro tipo de error: se propaga

# --- Escribir de una sola vez y ajustar tamaño ------------------------------
# 1) Actualizar toda la hoja desde A1 (incluye el encabezado)
retry(ws_form.update, values=valores_finales, range_name="A1")

# 2) Reducir la hoja para que no queden restos de filas antiguas debajo
retry(ws_form.resize, rows=len(valores_finales))

print(f"✅ Proceso finalizado. Filas eliminadas: {filas_eliminadas}")

