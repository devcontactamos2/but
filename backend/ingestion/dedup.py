"""
Limpieza de registros duplicados en candidatos.
Lógica:
  1. Por teléfono: si dos registros tienen el mismo teléfono, es la misma persona.
  2. Por nombre normalizado: si dos registros tienen el mismo nombre (sin tildes,
     sin mayúsculas, sin espacios extra), se asume duplicado.
En ambos casos se conserva el registro con mayor id (más reciente) y se eliminan los demás.
"""
import sys
import os
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db.database import get_connection


def _norm(nombre: str) -> str:
    n = unicodedata.normalize("NFD", nombre.lower().strip()).encode("ascii", "ignore").decode("ascii")
    return " ".join(n.split())


def run(log=None) -> dict:
    if log is None:
        log = []

    def emit(msg):
        try:
            print(msg, flush=True)
        except UnicodeEncodeError:
            print(msg.encode("ascii", "replace").decode("ascii"), flush=True)
        log.append(msg)

    conn = get_connection()
    elim_tel = 0
    elim_nom = 0

    try:
        with conn.cursor() as cur:

            # ── PASO 1: duplicados por teléfono ───────────────────────────────
            cur.execute("""
                SELECT telefono, COUNT(*) AS cnt
                FROM candidatos
                WHERE telefono IS NOT NULL AND telefono != ''
                GROUP BY telefono
                HAVING cnt > 1
                ORDER BY cnt DESC
            """)
            grupos_tel = cur.fetchall()
            emit(f"Grupos con teléfono duplicado: {len(grupos_tel)}")

            for g in grupos_tel:
                cur.execute("""
                    SELECT id, nombre, archivo, fecha_subida
                    FROM candidatos
                    WHERE telefono = %s
                    ORDER BY id DESC
                """, (g["telefono"],))
                registros = cur.fetchall()
                keeper = registros[0]
                for r in registros[1:]:
                    emit(f"  [DEL-TEL] id={r['id']} | duplicado de id={keeper['id']}")
                    cur.execute("DELETE FROM candidatos WHERE id = %s", (r["id"],))
                    elim_tel += 1

            conn.commit()  # confirmar fase 1
            emit(f"Fase 1 OK: {elim_tel} eliminados por teléfono")

            # ── PASO 2: duplicados por nombre normalizado ─────────────────────
            cur.execute("SELECT id, nombre, archivo FROM candidatos ORDER BY id DESC")
            todos = cur.fetchall()

            vistos = {}
            a_borrar = []

            for r in todos:
                nombre_norm = _norm(r["nombre"])
                if len(nombre_norm) < 4:
                    continue
                if nombre_norm in vistos:
                    emit(f"  [DEL-NOM] id={r['id']} | duplicado de id={vistos[nombre_norm]}")
                    a_borrar.append(r["id"])
                else:
                    vistos[nombre_norm] = r["id"]

            for rid in a_borrar:
                cur.execute("DELETE FROM candidatos WHERE id = %s", (rid,))
                elim_nom += 1

            conn.commit()  # confirmar fase 2
            emit(f"Fase 2 OK: {elim_nom} eliminados por nombre")

            # ── PASO 3: actualizar nombre_norm en registros restantes ─────────
            cur.execute("SELECT id, nombre FROM candidatos WHERE nombre_norm = '' OR nombre_norm IS NULL")
            sin_norm = cur.fetchall()
            for r in sin_norm:
                cur.execute(
                    "UPDATE candidatos SET nombre_norm = %s WHERE id = %s",
                    (_norm(r["nombre"]), r["id"]),
                )
            if sin_norm:
                conn.commit()
                emit(f"  nombre_norm actualizado en {len(sin_norm)} registros")

    finally:
        conn.close()

    total = elim_tel + elim_nom
    emit(f"Resultado: {elim_tel} eliminados por teléfono, {elim_nom} por nombre. Total removidos: {total}")
    return {
        "eliminados_telefono": elim_tel,
        "eliminados_nombre": elim_nom,
        "total_eliminados": total,
        "log": log,
    }


if __name__ == "__main__":
    resultado = run()
    print(f"\nResumen: {resultado['total_eliminados']} duplicados eliminados.")
