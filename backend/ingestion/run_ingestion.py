"""
Descarga, extrae e indexa los CVs desde Google Drive.
Ejecutar desde la carpeta backend/: python ingestion/run_ingestion.py
"""
import sys
import os
import tempfile
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from ingestion.drive_connector import listar_archivos_carpeta, descargar_archivo
from ingestion.extractor import extraer_texto, limpiar_nombre, extraer_nombre_de_texto, extraer_telefono, extraer_ciudad
from ingestion.indexer import ya_indexado, ya_existe_candidato, insertar_candidato, total_indexados, skip_por_nombre_archivo


def _cargar_municipios_norm() -> dict:
    """Carga la tabla municipio y retorna {nombre_normalizado: NOMBRE_EN_BD}."""
    from db.database import get_connection
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT municipio FROM municipio")
            rows = cur.fetchall()
    finally:
        conn.close()

    resultado = {}
    for r in rows:
        nombre = r["municipio"]
        nombre_norm = (
            unicodedata.normalize("NFD", nombre.lower())
            .encode("ascii", "ignore")
            .decode("ascii")
            .strip()
        )
        resultado[nombre_norm] = nombre
    return resultado


def run(log=None) -> dict:
    """
    log: lista opcional donde se acumulan mensajes de progreso.
    """
    if log is None:
        log = []

    def emit(msg):
        try:
            print(msg, flush=True)
        except UnicodeEncodeError:
            print(msg.encode("ascii", "replace").decode("ascii"), flush=True)
        log.append(msg)

    emit("Conectando con Google Drive...")
    archivos = listar_archivos_carpeta()
    emit(f"Archivos en carpeta: {len(archivos)}")

    emit("Cargando tabla de municipios...")
    try:
        municipios_norm = _cargar_municipios_norm()
        emit(f"Municipios cargados: {len(municipios_norm)}")
    except Exception as e:
        emit(f"  [WARN] No se pudo cargar municipios: {e} — ciudad quedará Sin especificar")
        municipios_norm = {}

    nuevos = 0
    ya_existentes = 0
    duplicados = 0
    escaneos = 0
    errores = 0

    with tempfile.TemporaryDirectory() as tmp_dir:
        for archivo in archivos:
            file_id = archivo["id"]
            file_name = archivo["name"]
            mime = archivo["mimeType"]
            created = archivo.get("createdTime", "")[:10]

            if ya_indexado(file_id):
                ya_existentes += 1
                emit(f"  [EXISTE]  {file_name[:70]}")
                continue

            # Pre-filtro rápido: detectar duplicado por nombre de archivo sin descargar
            es_skip, motivo_skip = skip_por_nombre_archivo(file_name)
            if es_skip:
                duplicados += 1
                emit(f"  [SKIP]    {file_name[:60]} — {motivo_skip}")
                continue

            ext = ".docx" if "wordprocessingml" in mime else ".pdf"
            ruta_tmp = os.path.join(tmp_dir, f"{file_id}{ext}")

            try:
                emit(f"  [DESCARG] {file_name[:70]}")
                descargar_archivo(file_id, ruta_tmp)

                emit(f"  [EXTRAE]  {file_name[:70]}")
                texto, es_escaneo = extraer_texto(ruta_tmp)
                nombre = extraer_nombre_de_texto(texto) or limpiar_nombre(file_name)
                telefono = extraer_telefono(texto)
                ciudad = extraer_ciudad(texto, municipios_norm) if not es_escaneo else None

                # Validar duplicado por nombre o teléfono
                es_dup, motivo = ya_existe_candidato(nombre, telefono)
                if es_dup:
                    duplicados += 1
                    emit(f"  [DUPLIC]  {nombre} — {motivo}")
                    continue

                emit(f"  [INSERT]  {nombre}" + (f" | {ciudad}" if ciudad else ""))
                insertar_candidato(
                    nombre=nombre,
                    archivo=file_name,
                    texto_completo=texto,
                    drive_file_id=file_id,
                    fecha_subida=created,
                    telefono=telefono,
                    ciudad=ciudad,
                    es_escaneo=es_escaneo,
                )

                if es_escaneo:
                    escaneos += 1
                    emit(f"  [ESCANEO] {nombre} — sin texto extraíble")
                else:
                    nuevos += 1
                    emit(f"  [OK]      {nombre} — {len(texto)} chars | ciudad: {ciudad or 'no detectada'}")

            except Exception as e:
                errores += 1
                emit(f"  [ERROR]   {file_name[:60]} — {e}")

    emit(f"Listo: {nuevos} nuevos, {escaneos} escaneos, {ya_existentes} ya indexados, {duplicados} duplicados omitidos, {errores} errores")
    return {
        "nuevos": nuevos,
        "escaneos": escaneos,
        "existentes": ya_existentes,
        "duplicados": duplicados,
        "errores": errores,
        "total": total_indexados(),
        "log": log,
    }


if __name__ == "__main__":
    print("Conectando con Google Drive...")
    stats = run()
    print(f"  Nuevos indexados      : {stats['nuevos']}")
    print(f"  Escaneados (sin texto): {stats['escaneos']}")
    print(f"  Ya existían           : {stats['existentes']}")
    print(f"  Errores               : {stats['errores']}")
    print(f"  Total en BD           : {stats['total']}")
