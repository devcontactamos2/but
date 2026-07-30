"""
Normaliza los teléfonos en la BD al formato 57XXXXXXXXXX.
- Registros con teléfono: convierte al nuevo formato.
- Registros sin teléfono: re-extrae desde texto_completo con los patrones actualizados.

Ejecutar desde backend/: python ingestion/normalize_phones.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db.database import get_connection
from ingestion.extractor import extraer_telefono, _normalizar_telefono


def main():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, nombre, telefono, texto_completo FROM candidatos ORDER BY id")
            rows = cur.fetchall()

        actualizados = 0
        sin_cambio = 0

        for r in rows:
            tel_actual = r["telefono"]
            tel_nuevo = None

            if tel_actual:
                tel_nuevo = _normalizar_telefono(tel_actual)
                if tel_nuevo is None:
                    tel_nuevo = tel_actual
            else:
                tel_nuevo = extraer_telefono(r["texto_completo"] or "")

            if tel_nuevo != tel_actual:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE candidatos SET telefono = %s WHERE id = %s",
                        (tel_nuevo, r["id"]),
                    )
                actualizados += 1
                print(f"  [{r['id']:>3}] {r['nombre']:<35} {str(tel_actual):<20} → {str(tel_nuevo)}")
            else:
                sin_cambio += 1

        print(f"\n  Actualizados : {actualizados}")
        print(f"  Sin cambio   : {sin_cambio}")
        print(f"  Total        : {len(rows)}")

    finally:
        conn.close()


if __name__ == "__main__":
    main()
