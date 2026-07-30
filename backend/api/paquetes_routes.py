import json
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from db.database import get_connection
from auth.dependencies import get_current_user, require_permission

router = APIRouter()

_ADMIN = Depends(require_permission("gestionar_paquetes"))


class PaqueteBody(BaseModel):
    nombre: str
    descripcion: str = ""
    palabras: list[str]
    departamento: str = ""


# ── LISTAR (todos los usuarios autenticados) ──────────────────────────────────

@router.get("")
def listar(_: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, nombre, descripcion, palabras, departamento, created_at "
                "FROM paquetes_busqueda ORDER BY nombre"
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    resultado = []
    for r in rows:
        try:
            palabras = json.loads(r["palabras"]) if r["palabras"] else []
        except Exception:
            palabras = [p.strip() for p in r["palabras"].split(",") if p.strip()]
        resultado.append({
            "id": r["id"],
            "nombre": r["nombre"],
            "descripcion": r["descripcion"] or "",
            "palabras": palabras,
            "departamento": r["departamento"] or "",
            "created_at": str(r["created_at"]),
        })
    return {"paquetes": resultado}


# ── CREAR ─────────────────────────────────────────────────────────────────────

@router.post("")
def crear(body: PaqueteBody, _: dict = _ADMIN):
    if not body.nombre.strip():
        raise HTTPException(status_code=400, detail="El nombre es obligatorio")
    if not body.palabras:
        raise HTTPException(status_code=400, detail="Debe incluir al menos una palabra clave")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO paquetes_busqueda (nombre, descripcion, palabras, departamento) "
                "VALUES (%s, %s, %s, %s)",
                (
                    body.nombre.strip(),
                    body.descripcion.strip(),
                    json.dumps(body.palabras, ensure_ascii=False),
                    body.departamento.strip() or None,
                ),
            )
            nuevo_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()

    return {"id": nuevo_id, "message": "Paquete creado"}


# ── ACTUALIZAR ────────────────────────────────────────────────────────────────

@router.put("/{paquete_id}")
def actualizar(paquete_id: int, body: PaqueteBody, _: dict = _ADMIN):
    if not body.nombre.strip():
        raise HTTPException(status_code=400, detail="El nombre es obligatorio")
    if not body.palabras:
        raise HTTPException(status_code=400, detail="Debe incluir al menos una palabra clave")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM paquetes_busqueda WHERE id = %s", (paquete_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Paquete no encontrado")
            cur.execute(
                "UPDATE paquetes_busqueda SET nombre=%s, descripcion=%s, palabras=%s, departamento=%s "
                "WHERE id = %s",
                (
                    body.nombre.strip(),
                    body.descripcion.strip(),
                    json.dumps(body.palabras, ensure_ascii=False),
                    body.departamento.strip() or None,
                    paquete_id,
                ),
            )
        conn.commit()
    finally:
        conn.close()

    return {"message": "Paquete actualizado"}


# ── ELIMINAR ──────────────────────────────────────────────────────────────────

@router.delete("/{paquete_id}")
def eliminar(paquete_id: int, _: dict = _ADMIN):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM paquetes_busqueda WHERE id = %s", (paquete_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Paquete no encontrado")
            cur.execute("DELETE FROM paquetes_busqueda WHERE id = %s", (paquete_id,))
        conn.commit()
    finally:
        conn.close()

    return {"message": "Paquete eliminado"}
