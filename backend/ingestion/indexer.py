import re
import unicodedata
from db.database import get_connection


def _norm_nombre(nombre: str) -> str:
    """Normaliza un nombre para comparación: sin tildes, minúsculas, espacios únicos."""
    n = unicodedata.normalize("NFD", nombre.lower().strip()).encode("ascii", "ignore").decode("ascii")
    return " ".join(n.split())


def ya_indexado(drive_file_id: str) -> bool:
    """True si el archivo de Drive ya fue procesado antes."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM candidatos WHERE drive_file_id = %s", (drive_file_id,))
            return cur.fetchone() is not None
    finally:
        conn.close()


def ya_existe_candidato(nombre: str, telefono: str | None) -> tuple[bool, str]:
    """
    Verifica si la persona ya está en la BD por teléfono (prioritario)
    o por nombre normalizado.
    Retorna (True, motivo) o (False, "").
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # 1. Por teléfono (más confiable)
            if telefono:
                cur.execute(
                    "SELECT id, nombre FROM candidatos WHERE telefono = %s LIMIT 1",
                    (telefono,),
                )
                row = cur.fetchone()
                if row:
                    return True, f"teléfono ya registrado — {row['nombre']} (id {row['id']})"

            # 2. Por nombre normalizado
            nombre_norm = _norm_nombre(nombre)
            if len(nombre_norm) >= 4:
                cur.execute(
                    "SELECT id, nombre FROM candidatos WHERE nombre_norm = %s LIMIT 1",
                    (nombre_norm,),
                )
                row = cur.fetchone()
                if row:
                    return True, f"nombre ya registrado — {row['nombre']} (id {row['id']})"

            return False, ""
    finally:
        conn.close()


def skip_por_nombre_archivo(nombre_archivo: str) -> tuple[bool, str]:
    """
    Intenta detectar duplicados usando SOLO el nombre del archivo,
    sin necesidad de descargar ni extraer el PDF.

    Caso 1 — nombre es una cédula (solo dígitos, 6-12 chars):
      busca ese número en texto_completo de la BD.
    Caso 2 — cualquier otro nombre:
      aplica limpiar_nombre() para extraer el nombre del candidato,
      normaliza y busca con LIKE en nombre_norm.

    Retorna (True, motivo) si se puede saltar, (False, "") si hay que descargar.
    """
    import os
    from ingestion.extractor import limpiar_nombre

    sin_ext = os.path.splitext(nombre_archivo)[0].strip()

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # Caso 1: nombre de archivo es una cédula pura
            if re.fullmatch(r"\d{6,12}", sin_ext):
                cur.execute(
                    "SELECT id, nombre FROM candidatos WHERE texto_completo LIKE %s LIMIT 1",
                    (f"%{sin_ext}%",),
                )
                row = cur.fetchone()
                if row:
                    return True, f"cédula {sin_ext} ya en BD — {row['nombre']} (id {row['id']})"
                return False, ""

            # Caso 2: extraer nombre limpio con limpiar_nombre y buscar LIKE
            nombre_clean = limpiar_nombre(nombre_archivo)
            if nombre_clean and nombre_clean != "Sin nombre":
                nombre_norm = _norm_nombre(nombre_clean)
                # Tomar las primeras 2-3 palabras para búsqueda parcial
                palabras = nombre_norm.split()
                if len(palabras) >= 2:
                    fragmento = " ".join(palabras[:3])
                    cur.execute(
                        "SELECT id, nombre FROM candidatos WHERE nombre_norm LIKE %s LIMIT 1",
                        (f"%{fragmento}%",),
                    )
                    row = cur.fetchone()
                    if row:
                        return True, f"nombre '{nombre_clean}' ya en BD — {row['nombre']} (id {row['id']})"

    finally:
        conn.close()

    return False, ""


def insertar_candidato(
    nombre: str,
    archivo: str,
    texto_completo: str,
    drive_file_id: str,
    fecha_subida: str,
    telefono: str | None = None,
    ciudad: str | None = None,
    es_escaneo: bool = False,
) -> int:
    conn = get_connection()
    nombre_norm = _norm_nombre(nombre)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO candidatos
                  (nombre, nombre_norm, profesion, ciudad, experiencia_anios,
                   fecha_subida, archivo, texto_completo, telefono, drive_file_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    nombre,
                    nombre_norm,
                    "Sin especificar",
                    ciudad or "Sin especificar",
                    0,
                    fecha_subida,
                    archivo,
                    texto_completo if not es_escaneo else "[PDF escaneado - sin texto extraíble]",
                    telefono,
                    drive_file_id,
                ),
            )
            conn.commit()
            return cur.lastrowid
    finally:
        conn.close()


def total_indexados() -> int:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM candidatos")
            return cur.fetchone()["n"]
    finally:
        conn.close()
