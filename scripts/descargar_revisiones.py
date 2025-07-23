#!/usr/bin/env python3
"""
descargar_revisiones.py (v3.1)
==============================
Descarga todas las revisiones (versiones) de Google Sheets y las guarda localmente
como archivos `.xlsx`, organizados por subcarpetas.

Corregido el *SyntaxError* en la definición de `build_service_and_creds` y añadido
`Any` al typing.

Uso típico
---------
    python3 scripts/descargar_revisiones.py \
        --folder 1n918yM6o7z9_VaEqY_4rR1-v_63t7_QH \
        --prefix OPERADOR_

Requisitos
~~~~~~~~~~
    pip install --upgrade google-api-python-client google-auth requests tqdm
"""

from __future__ import annotations

import argparse
import logging
import pathlib
import re
import sys
import time
from datetime import datetime
from typing import Any, List, Tuple

from google.auth.transport.requests import AuthorizedSession, Request
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from tqdm import tqdm

# -----------------------------------------------------------------------------
# Configuración
# -----------------------------------------------------------------------------
DEFAULT_CREDS_PATH = "config/creds.json"
DEFAULT_OUT_DIR = pathlib.Path("/home/hiddenroute/Escritorio/proyecto_datos/DELIRIUM")
DEFAULT_DELAY = 0.4  # segundos entre revisiones
EXPORT_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

# -----------------------------------------------------------------------------
# Autenticación y cliente
# -----------------------------------------------------------------------------

def build_service_and_creds(creds_path: str) -> Tuple[Any, Credentials]:
    """Devuelve (service, creds) para la Drive API v3."""
    creds: Credentials = Credentials.from_service_account_file(creds_path, scopes=SCOPES)
    service = build("drive", "v3", credentials=creds, cache_discovery=False)
    return service, creds

# -----------------------------------------------------------------------------
# Utils para obtener IDs
# -----------------------------------------------------------------------------

def load_ids_from_file(ids_source: str) -> List[str]:
    if ids_source == "-":
        return [line.strip() for line in sys.stdin if line.strip()]
    path = pathlib.Path(ids_source)
    if not path.exists():
        raise FileNotFoundError(f"No se encontró la lista de IDs: {ids_source}")
    return [line.strip() for line in path.read_text().splitlines() if line.strip()]


def load_ids_from_folder(service, folder_id: str, prefix: str | None = None) -> List[str]:
    q = [f"'{folder_id}' in parents", "mimeType='application/vnd.google-apps.spreadsheet'"]
    if prefix:
        q.append(f"name contains '{prefix}'")
    query = " and ".join(q)

    ids: List[str] = []
    page_token = None
    while True:
        resp = (
            service.files()
            .list(
                q=query,
                fields="nextPageToken, files(id)",
                pageToken=page_token,
                pageSize=1000,
            )
            .execute()
        )
        ids.extend([f["id"] for f in resp.get("files", [])])
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return ids

# -----------------------------------------------------------------------------
# Revisions helpers
# -----------------------------------------------------------------------------

def list_revisions(service, file_id: str):
    revs = []
    page_token = None
    while True:
        resp = (
            service.revisions()
            .list(
                fileId=file_id,
                fields="nextPageToken,revisions(id,modifiedTime)",
                pageToken=page_token,
            )
            .execute()
        )
        revs.extend(resp.get("revisions", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return revs


def download_revision(service, creds: Credentials, file_id: str, rev: dict, dest_dir: pathlib.Path):
    rev_id = rev["id"]
    mod_iso = rev["modifiedTime"]

    meta = (
        service.revisions()
        .get(fileId=file_id, revisionId=rev_id, fields="exportLinks")
        .execute()
    )
    export_url = meta.get("exportLinks", {}).get(EXPORT_MIME)
    if not export_url:
        raise RuntimeError("Revisión sin exportLinks para XLSX")

    if not creds.valid:
        creds.refresh(Request())
    ses = AuthorizedSession(creds)
    resp = ses.get(export_url, timeout=120)
    resp.raise_for_status()

    ts = datetime.fromisoformat(mod_iso.replace("Z", "+00:00")).strftime("%Y-%m-%dT%H-%M-%SZ")
    fname = f"{dest_dir.name}_{ts}.xlsx"
    outfile = dest_dir / fname
    outfile.write_bytes(resp.content)
    return outfile

# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description="Descarga revisiones de Google Sheets")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--ids", help="Archivo con IDs (uno por línea) o '-' para stdin")
    src.add_argument("--folder", help="ID de la carpeta Drive con los Spreadsheets")
    p.add_argument("--prefix", default="", help="Prefijo para filtrar nombres (solo con --folder)")
    p.add_argument("--creds", default=DEFAULT_CREDS_PATH, help="Ruta a creds.json")
    p.add_argument("--out", default=str(DEFAULT_OUT_DIR), help="Directorio raíz de salida")
    p.add_argument("--delay", type=float, default=DEFAULT_DELAY, help="Segundos entre descargas")
    args = p.parse_args()

    log_dir = pathlib.Path("logs"); log_dir.mkdir(exist_ok=True)
    log_file = log_dir / f"descargar_revisiones_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    logging.basicConfig(filename=log_file, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.info("Inicio de ejecución")

    service, creds = build_service_and_creds(args.creds)

    if args.folder:
        ids = load_ids_from_folder(service, args.folder, args.prefix or None)
        if not ids:
            print("No se encontraron Spreadsheets con los criterios indicados.")
            return
    else:
        ids = load_ids_from_file(args.ids)

    root_out = pathlib.Path(args.out); root_out.mkdir(parents=True, exist_ok=True)

    for file_id in ids:
        try:
            title = service.files().get(fileId=file_id, fields="name").execute()["name"].strip()
            title_clean = re.sub(r"\s+", "_", title)
            dest_dir = root_out / title_clean; dest_dir.mkdir(exist_ok=True)

            revs = list_revisions(service, file_id)
            logging.info("%s: %d revisiones", title, len(revs))

            for rev in tqdm(revs, desc=title_clean, unit="rev"):
                ts = datetime.fromisoformat(rev["modifiedTime"].replace("Z", "+00:00")).strftime("%Y-%m-%dT%H-%M-%SZ")
                expected = dest_dir / f"{dest_dir.name}_{ts}.xlsx"
                if expected.exists():
                    continue
                try:
                    download_revision(service, creds, file_id, rev, dest_dir)
                    time.sleep(args.delay)
                except Exception as e:
                    logging.error("Revisión %s de %s falló: %s", rev["id"], title, e)
        except HttpError as e:
            logging.error("HttpError con %s: %s", file_id, e)
        except Exception as ex:
            logging.error("Error inesperado con %s: %s", file_id, ex)

    print("Descarga finalizada. Revisa el directorio de salida y los logs para más detalles.")
    logging.info("Proceso terminado")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Interrumpido por el usuario.")

