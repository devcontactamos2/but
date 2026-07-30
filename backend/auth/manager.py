import jwt
import bcrypt
from datetime import datetime, timedelta, timezone

SECRET_KEY = "ats-but-secret-key-2024-change-in-production"
ALGORITHM = "HS256"
EXPIRE_HOURS = 8

PERMISOS_DISPONIBLES = {
    "buscar":             "Buscar candidatos en la plataforma",
    "ver_cv":             "Ver el contenido completo de una hoja de vida",
    "exportar":           "Exportar resultados a Excel",
    "sincronizar":        "Actualizar CVs desde Google Drive",
    "gestionar_usuarios": "Crear, editar y eliminar usuarios del sistema",
    "gestionar_paquetes": "Crear, editar y eliminar paquetes de búsqueda",
}

PERMISOS_POR_PERFIL = {
    "coordinadora": ["buscar", "ver_cv", "exportar", "sincronizar", "gestionar_usuarios", "gestionar_paquetes"],
    "psicologa":    ["buscar", "ver_cv"],
}


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def create_token(user_id: int, nombre: str, email: str, perfil: str, permisos: list[str]) -> str:
    payload = {
        "sub": str(user_id),
        "nombre": nombre,
        "email": email,
        "perfil": perfil,
        "permisos": permisos,
        "exp": datetime.now(timezone.utc) + timedelta(hours=EXPIRE_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
