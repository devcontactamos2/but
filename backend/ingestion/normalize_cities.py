"""
Re-extrae la ciudad de todos los candidatos existentes y actualiza la BD.
Ejecutar desde backend/: python ingestion/normalize_cities.py
"""
import sys
import os
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db.database import get_connection
from ingestion.extractor import extraer_ciudad


def cargar_municipios_norm() -> dict:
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


def run():
    print("Cargando municipios...")
    municipios_norm = cargar_municipios_norm()
    print(f"  {len(municipios_norm)} municipios cargados")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, nombre, texto_completo FROM candidatos "
                "WHERE texto_completo IS NOT NULL "
                "AND texto_completo != '[PDF escaneado - sin texto extraíble]'"
            )
            candidatos = cur.fetchall()
    finally:
        conn.close()

    print(f"  {len(candidatos)} candidatos a procesar")

    actualizados = 0
    sin_ciudad = 0

    conn = get_connection()
    try:
        for c in candidatos:
            ciudad = extraer_ciudad(c["texto_completo"], municipios_norm)
            if ciudad:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE candidatos SET ciudad = %s WHERE id = %s",
                        (ciudad, c["id"]),
                    )
                conn.commit()
                actualizados += 1
                print(f"  [OK] {c['nombre'][:40]:<40} -> {ciudad}")
            else:
                sin_ciudad += 1
                print(f"  [--] {c['nombre'][:40]:<40} -> sin ciudad")
    finally:
        conn.close()

    print(f"\nResultado: {actualizados} actualizados, {sin_ciudad} sin ciudad detectada")


if __name__ == "__main__":
    run()
