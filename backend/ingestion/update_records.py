"""
Actualiza nombre y teléfono en registros ya indexados usando el texto almacenado.
Ejecutar desde backend/: python ingestion/update_records.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db.database import get_connection
from ingestion.extractor import extraer_nombre_de_texto, extraer_telefono, limpiar_nombre


def run():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, nombre, archivo, texto_completo FROM candidatos")
            registros = cur.fetchall()
    finally:
        conn.close()

    print(f"Procesando {len(registros)} registros...\n")

    actualizados = 0
    sin_nombre = 0
    con_telefono = 0

    for r in registros:
        nombre_texto = extraer_nombre_de_texto(r["texto_completo"])
        nombre_final = nombre_texto or limpiar_nombre(r["archivo"])
        telefono = extraer_telefono(r["texto_completo"])

        fuente = "texto" if nombre_texto else "archivo"
        tel_str = telefono if telefono else "no encontrado"

        print(f"  ID {r['id']:2} | {fuente:7} | {nombre_final:<35} | tel: {tel_str}")

        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE candidatos SET nombre = %s, telefono = %s WHERE id = %s",
                    (nombre_final, telefono, r["id"]),
                )
        finally:
            conn.close()

        actualizados += 1
        if not nombre_texto:
            sin_nombre += 1
        if telefono:
            con_telefono += 1

    print()
    print("─" * 55)
    print(f"  Registros actualizados : {actualizados}")
    print(f"  Nombre desde texto CV  : {actualizados - sin_nombre}")
    print(f"  Nombre desde archivo   : {sin_nombre}")
    print(f"  Con teléfono extraído  : {con_telefono}")
    print("─" * 55)


if __name__ == "__main__":
    run()
