import os
from googleapiclient.discovery import build
from google.oauth2 import service_account

FOLDER_ID = "18wzu2DI6alCgqS79Wee4VzuIrOe9SFsv"
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

# Ruta al JSON de la Service Account
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
CREDENTIALS_PATH = os.path.join(_BASE_DIR, "testclaude-490020-13909ba2c69d.json")


def _get_service():
    creds = service_account.Credentials.from_service_account_file(
        CREDENTIALS_PATH, scopes=SCOPES
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def listar_archivos_carpeta(folder_id: str = FOLDER_ID) -> list[dict]:
    """
    Devuelve todos los archivos PDF y DOCX de la carpeta y sus subcarpetas.
    Los archivos de subcarpetas van PRIMERO — tienen mayor probabilidad de ser
    registros nuevos y deben procesarse antes de que la ingesta se interrumpa.
    """
    service = _get_service()
    desde_subcarpetas, desde_root = _listar_separado(service, folder_id)
    return desde_subcarpetas + desde_root


def _listar_separado(service, folder_id: str) -> tuple[list[dict], list[dict]]:
    """
    Retorna (archivos_de_subcarpetas, archivos_del_root).
    Así la ingesta procesa primero los archivos de subcarpetas.
    """
    archivos_root = []
    archivos_subs = []
    page_token = None

    # Archivos PDF y DOCX directamente en esta carpeta
    while True:
        response = service.files().list(
            q=f"'{folder_id}' in parents and trashed = false and ("
              f"mimeType = 'application/pdf' or "
              f"mimeType = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')",
            fields="nextPageToken, files(id, name, mimeType, size, createdTime, modifiedTime)",
            pageSize=100,
            pageToken=page_token,
        ).execute()
        archivos_root.extend(response.get("files", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    # Subcarpetas: recolectar sus archivos recursivamente
    page_token = None
    while True:
        response = service.files().list(
            q=f"'{folder_id}' in parents and trashed = false "
              f"and mimeType = 'application/vnd.google-apps.folder'",
            fields="nextPageToken, files(id, name)",
            pageSize=100,
            pageToken=page_token,
        ).execute()
        for sub in response.get("files", []):
            sub_subs, sub_root = _listar_separado(service, sub["id"])
            archivos_subs.extend(sub_subs)
            archivos_subs.extend(sub_root)
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return archivos_subs, archivos_root


def _listar_recursivo(service, folder_id: str) -> list[dict]:
    subs, root = _listar_separado(service, folder_id)
    return subs + root


def descargar_archivo(file_id: str, destino: str) -> str:
    """Descarga un archivo de Drive al disco local. Retorna la ruta."""
    from googleapiclient.http import MediaIoBaseDownload
    import io

    service = _get_service()
    request = service.files().get_media(fileId=file_id)
    os.makedirs(os.path.dirname(destino), exist_ok=True)

    with open(destino, "wb") as fh:
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()

    return destino


def extraer_nombre_candidato(nombre_archivo: str) -> str:
    """
    El formato del archivo es:
    '2026-06-22 — Reclutador correo — NOMBRE CANDIDATO.pdf'
    Solo nos interesa el nombre del candidato (última parte antes de la extensión).
    """
    sin_extension = os.path.splitext(nombre_archivo)[0]
    partes = sin_extension.split(" — ")
    if len(partes) >= 3:
        return partes[-1].strip().title()
    return sin_extension.strip().title()
