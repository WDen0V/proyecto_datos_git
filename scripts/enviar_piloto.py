import csv, os, time, random
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, ElementClickInterceptedException)

# === RUTAS ===
BASE = "/home/hiddenroute/Escritorio/proyecto_datos"
CSV_PATH = os.path.join(BASE, "WHATSAPP", "numeros.csv")
LOG_DIR  = os.path.join(BASE, "logs");  os.makedirs(LOG_DIR, exist_ok=True)

MAX_MSG  = 5
PAUSA    = 15
MENSAJES = [
  "Hola, por favor desestimá este mensaje. Estoy haciendo pruebas. Gracias. Atentamente, Manuel.",
  "Buenas, este es solo un mensaje de prueba. Podés ignorarlo. Muchas gracias. Saludos, Manuel."
]

# === CARGAR CSV ===
with open(CSV_PATH, newline="", encoding="utf-8") as f:
    registros = list(csv.DictReader(f))
pendientes = [r for r in registros if not r["ENVIADO"].strip()][:MAX_MSG]

hoy_file = datetime.now().strftime("%d-%m-%Y")
hoy_txt  = datetime.now().strftime("%d/%m/%Y")
log_path = os.path.join(LOG_DIR, f"enviados_{hoy_file}.txt")

# === WHATSAPP WEB ===
driver = webdriver.Firefox()
driver.get("https://web.whatsapp.com")
input("Escaneá el QR y pulsa Enter…")

for fila in pendientes:
    num     = fila["NUMEROS"].strip()
    mensaje = random.choice(MENSAJES)
    link    = f"https://web.whatsapp.com/send?phone=54{num}&text={mensaje.replace(' ', '%20')}"

    print(f"Enviando a {num}…")
    driver.get(link)

    try:
        # 1) esperar caja de texto
        WebDriverWait(driver, 25).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR,"div[role='textbox'][contenteditable='true']"))
        )
        # 2) esperar botón
        boton = WebDriverWait(driver, 15).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR,"button[aria-label='Enviar']"))
        )

        try:
            # desplazar y clic normal
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", boton)
            boton.click()
        except ElementClickInterceptedException:
            # clic JS directo si algo lo tapa
            driver.execute_script("arguments[0].click();", boton)

    except (TimeoutException, ElementClickInterceptedException):
        # plan C: Enter en la caja de texto
        try:
            caja = driver.find_element(By.CSS_SELECTOR,"div[role='textbox'][contenteditable='true']")
            caja.send_keys(Keys.ENTER)
        except Exception as e:
            print(f"❌  {num}: no se logró enviar → {e}")
            with open(os.path.join(LOG_DIR,f"fallo_{num}.html"),"w",encoding="utf-8") as h:
                h.write(driver.page_source)
            continue        # siguiente número

    # ✅ éxito
    print("✔️ Enviado")
    fila["ENVIADO"], fila["FECHA DE INTENTO"] = "SI", hoy_txt
    with open(log_path,"a",encoding="utf-8") as lg:
        lg.write(f"{num} | SI | {hoy_txt} | {mensaje}\n")
    time.sleep(PAUSA)

# === GUARDAR CSV ===
with open(CSV_PATH,"w",newline="",encoding="utf-8") as f:
    wr = csv.DictWriter(f, fieldnames=registros[0].keys())
    wr.writeheader(); wr.writerows(registros)

driver.quit()
print("💬 Piloto terminado: revisá CSV y log.")

