from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from db.database import get_connection
from auth.manager import verify_password, create_token
from auth.dependencies import get_current_user
from fastapi import Depends

router = APIRouter()


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/login")
def login(body: LoginRequest):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT u.id, u.nombre, u.email, u.password_hash, u.perfil, u.activo "
                "FROM usuarios u WHERE u.email = %s",
                (body.email,),
            )
            user = cur.fetchone()
    finally:
        conn.close()

    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")

    if not user["activo"]:
        raise HTTPException(status_code=403, detail="Usuario inactivo")

    # Cargar permisos del usuario
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT p.nombre FROM permisos p "
                "INNER JOIN usuario_permisos up ON up.permiso_id = p.id "
                "WHERE up.usuario_id = %s",
                (user["id"],),
            )
            permisos = [r["nombre"] for r in cur.fetchall()]
    finally:
        conn.close()

    token = create_token(
        user_id=user["id"],
        nombre=user["nombre"],
        email=user["email"],
        perfil=user["perfil"],
        permisos=permisos,
    )
    return {
        "token": token,
        "nombre": user["nombre"],
        "perfil": user["perfil"],
        "permisos": permisos,
    }


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {
        "nombre": user["nombre"],
        "email": user["email"],
        "perfil": user["perfil"],
        "permisos": user["permisos"],
    }
