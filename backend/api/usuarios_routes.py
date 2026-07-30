from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from db.database import get_connection
from auth.manager import hash_password, PERMISOS_DISPONIBLES, PERMISOS_POR_PERFIL
from auth.dependencies import require_permission

router = APIRouter()

_ADMIN = Depends(require_permission("gestionar_usuarios"))


class NuevoUsuario(BaseModel):
    nombre: str
    email: str
    password: str
    perfil: str
    permisos: list[str] = []


class ActualizarPermisos(BaseModel):
    permisos: list[str]


class ActualizarUsuario(BaseModel):
    nombre: str | None = None
    perfil: str | None = None
    activo: bool | None = None
    password: str | None = None


# ── LISTAR ────────────────────────────────────────────────────────────────────

@router.get("")
def listar_usuarios(user=_ADMIN):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, nombre, email, perfil, activo, created_at FROM usuarios ORDER BY nombre"
            )
            usuarios = cur.fetchall()
            for u in usuarios:
                u["created_at"] = str(u["created_at"])
                cur.execute(
                    "SELECT p.nombre FROM permisos p "
                    "INNER JOIN usuario_permisos up ON up.permiso_id = p.id "
                    "WHERE up.usuario_id = %s",
                    (u["id"],),
                )
                u["permisos"] = [r["nombre"] for r in cur.fetchall()]
    finally:
        conn.close()
    return {"usuarios": usuarios}


# ── CREAR ─────────────────────────────────────────────────────────────────────

@router.post("")
def crear_usuario(body: NuevoUsuario, user=_ADMIN):
    if body.perfil not in ("coordinadora", "psicologa"):
        raise HTTPException(status_code=400, detail="Perfil inválido")

    permisos_asignar = body.permisos if body.permisos else PERMISOS_POR_PERFIL[body.perfil]
    invalidos = [p for p in permisos_asignar if p not in PERMISOS_DISPONIBLES]
    if invalidos:
        raise HTTPException(status_code=400, detail=f"Permisos inválidos: {invalidos}")

    hashed = hash_password(body.password)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    "INSERT INTO usuarios (nombre, email, password_hash, perfil, activo) "
                    "VALUES (%s, %s, %s, %s, 1)",
                    (body.nombre, body.email, hashed, body.perfil),
                )
                nuevo_id = cur.lastrowid
            except Exception:
                raise HTTPException(status_code=409, detail="El correo ya está registrado")

            for nombre_p in permisos_asignar:
                cur.execute("SELECT id FROM permisos WHERE nombre = %s", (nombre_p,))
                p = cur.fetchone()
                if p:
                    cur.execute(
                        "INSERT IGNORE INTO usuario_permisos (usuario_id, permiso_id) VALUES (%s, %s)",
                        (nuevo_id, p["id"]),
                    )
        conn.commit()
    finally:
        conn.close()

    return {"id": nuevo_id, "message": "Usuario creado"}


# ── ACTUALIZAR ────────────────────────────────────────────────────────────────

@router.put("/{usuario_id}")
def actualizar_usuario(usuario_id: int, body: ActualizarUsuario, user=_ADMIN):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM usuarios WHERE id = %s", (usuario_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Usuario no encontrado")

            if body.nombre is not None:
                cur.execute("UPDATE usuarios SET nombre = %s WHERE id = %s", (body.nombre, usuario_id))
            if body.perfil is not None:
                if body.perfil not in ("coordinadora", "psicologa"):
                    raise HTTPException(status_code=400, detail="Perfil inválido")
                cur.execute("UPDATE usuarios SET perfil = %s WHERE id = %s", (body.perfil, usuario_id))
            if body.activo is not None:
                cur.execute("UPDATE usuarios SET activo = %s WHERE id = %s", (int(body.activo), usuario_id))
            if body.password:
                cur.execute(
                    "UPDATE usuarios SET password_hash = %s WHERE id = %s",
                    (hash_password(body.password), usuario_id),
                )
        conn.commit()
    finally:
        conn.close()
    return {"message": "Usuario actualizado"}


# ── PERMISOS ──────────────────────────────────────────────────────────────────

@router.put("/{usuario_id}/permisos")
def actualizar_permisos(usuario_id: int, body: ActualizarPermisos, user=_ADMIN):
    invalidos = [p for p in body.permisos if p not in PERMISOS_DISPONIBLES]
    if invalidos:
        raise HTTPException(status_code=400, detail=f"Permisos inválidos: {invalidos}")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM usuarios WHERE id = %s", (usuario_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Usuario no encontrado")

            cur.execute("DELETE FROM usuario_permisos WHERE usuario_id = %s", (usuario_id,))
            for nombre_p in body.permisos:
                cur.execute("SELECT id FROM permisos WHERE nombre = %s", (nombre_p,))
                p = cur.fetchone()
                if p:
                    cur.execute(
                        "INSERT IGNORE INTO usuario_permisos (usuario_id, permiso_id) VALUES (%s, %s)",
                        (usuario_id, p["id"]),
                    )
        conn.commit()
    finally:
        conn.close()
    return {"message": "Permisos actualizados"}


# ── ELIMINAR ──────────────────────────────────────────────────────────────────

@router.delete("/{usuario_id}")
def eliminar_usuario(usuario_id: int, user=_ADMIN):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM usuarios WHERE id = %s", (usuario_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Usuario no encontrado")
            cur.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))
        conn.commit()
    finally:
        conn.close()
    return {"message": "Usuario eliminado"}


# ── PERMISOS DISPONIBLES ──────────────────────────────────────────────────────

@router.get("/permisos-disponibles")
def permisos_disponibles(user=_ADMIN):
    return {
        "permisos": [
            {"nombre": k, "descripcion": v}
            for k, v in PERMISOS_DISPONIBLES.items()
        ],
        "por_perfil": PERMISOS_POR_PERFIL,
    }
