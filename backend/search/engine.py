import re
import unicodedata
from db.database import get_connection


def _normalizar(texto: str) -> str:
    return unicodedata.normalize("NFD", texto.lower()).encode("ascii", "ignore").decode("ascii")


def _calcular_similitud(query: str, nombre: str, profesion: str, texto: str) -> float:
    """
    Porcentaje de palabras de la query que aparecen como palabra completa
    en el texto del candidato (nombre + profesion + texto_completo).
    100.0 = todas las palabras encontradas.
    """
    palabras = [w for w in _normalizar(query).split() if len(w) >= 3]
    if not palabras:
        return 100.0
    base = _normalizar(f"{nombre} {profesion} {texto}")
    encontradas = sum(
        1 for p in palabras
        if re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", base)
    )
    return round(encontradas / len(palabras) * 100, 1)


def _build_snippet(texto: str, query: str, window: int = 220) -> str:
    norm_texto = _normalizar(texto)
    norm_query = _normalizar(query)
    pos = norm_texto.find(norm_query)

    if pos == -1:
        fragmento = texto[:window] + ("..." if len(texto) > window else "")
    else:
        inicio = max(0, pos - 80)
        fin = min(len(texto), pos + window)
        fragmento = ("..." if inicio > 0 else "") + texto[inicio:fin] + ("..." if fin < len(texto) else "")

    pattern = re.compile(re.escape(query), re.IGNORECASE)
    highlighted = pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", fragmento)
    if "<mark>" not in highlighted:
        norm_pat = re.compile(re.escape(norm_query), re.IGNORECASE)
        highlighted = norm_pat.sub(f"<mark>\\g<0></mark>", _normalizar(fragmento))
    return highlighted


def buscar(
    query: str,
    limit: int = 20,
    ciudad: str | None = None,
    departamento: str | None = None,
) -> list[dict]:
    if not query or not query.strip():
        return []

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # Pedimos más candidatos a MySQL para que el reordenamiento por similitud
            # tenga suficientes opciones antes de aplicar el límite final.
            sql_limit = max(limit * 8, 150)

            sql = """
                SELECT c.id, c.nombre, c.profesion, c.ciudad, c.experiencia_anios,
                       c.fecha_subida, c.archivo, c.texto_completo, c.telefono,
                       MATCH(c.nombre, c.profesion, c.texto_completo) AGAINST (%s IN BOOLEAN MODE) AS relevancia
                FROM candidatos c
                WHERE MATCH(c.nombre, c.profesion, c.texto_completo) AGAINST (%s IN BOOLEAN MODE)
            """
            params = [query, query]

            if ciudad:
                sql += " AND UPPER(c.ciudad) = UPPER(%s)"
                params.append(ciudad)

            if departamento:
                sql += """
                    AND EXISTS (
                        SELECT 1 FROM municipio m
                        INNER JOIN departamentos d ON m.id_departamento = d.id
                        WHERE c.ciudad COLLATE utf8mb4_general_ci = m.municipio
                        AND d.departamento = %s
                    )
                """
                params.append(departamento)

            sql += " ORDER BY relevancia DESC LIMIT %s"
            params.append(sql_limit)
            cur.execute(sql, params)
            rows = cur.fetchall()
    finally:
        conn.close()

    vistos_nombres = set()
    vistos_telefonos = set()
    candidatos = []

    for r in rows:
        nombre_key = _normalizar(r["nombre"]).strip()
        tel_key = (r.get("telefono") or "").strip()

        if nombre_key and nombre_key in vistos_nombres:
            continue
        if tel_key and tel_key in vistos_telefonos:
            continue

        if nombre_key:
            vistos_nombres.add(nombre_key)
        if tel_key:
            vistos_telefonos.add(tel_key)

        similitud = _calcular_similitud(
            query,
            r["nombre"],
            r["profesion"],
            r["texto_completo"],
        )

        candidatos.append({
            "id": r["id"],
            "nombre": r["nombre"],
            "profesion": r["profesion"],
            "ciudad": r["ciudad"],
            "experiencia_anios": r["experiencia_anios"],
            "fecha_subida": str(r["fecha_subida"]),
            "archivo": r["archivo"],
            "snippet": _build_snippet(r["texto_completo"], query),
            "telefono": r.get("telefono") or None,
            "similitud": similitud,
        })

    # Reordenar por similitud descendente y aplicar límite final
    candidatos.sort(key=lambda x: x["similitud"], reverse=True)
    return candidatos[:limit]


def obtener_por_id(candidato_id: int) -> dict | None:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM candidatos WHERE id = %s", (candidato_id,))
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        return None
    row["fecha_subida"] = str(row["fecha_subida"])
    row["created_at"] = str(row["created_at"])
    return row


def listar_departamentos() -> list[str]:
    """Retorna departamentos que tienen al menos un candidato con ciudad reconocida."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT DISTINCT d.departamento
                FROM departamentos d
                INNER JOIN municipio m ON m.id_departamento = d.id
                INNER JOIN candidatos c
                    ON c.ciudad COLLATE utf8mb4_general_ci = m.municipio
                WHERE c.ciudad NOT IN ('Sin especificar', '')
                ORDER BY d.departamento
                """
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    return [r["departamento"] for r in rows]


def listar_ciudades() -> list[str]:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT DISTINCT ciudad FROM candidatos "
                "WHERE ciudad IS NOT NULL AND ciudad NOT IN ('Sin especificar', '') "
                "ORDER BY ciudad"
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    return [r["ciudad"] for r in rows]


def listar_todos(limit: int = 50) -> list[dict]:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nombre, profesion, ciudad, experiencia_anios, fecha_subida, archivo
                FROM candidatos
                ORDER BY fecha_subida DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    for r in rows:
        r["fecha_subida"] = str(r["fecha_subida"])
    return rows
