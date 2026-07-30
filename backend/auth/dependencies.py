import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from auth.manager import decode_token

_bearer = HTTPBearer()


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(_bearer)) -> dict:
    try:
        return decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Sesión expirada, inicia sesión nuevamente")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token inválido")


def require_permission(permiso: str):
    """Dependencia que exige que el usuario tenga el permiso dado."""
    def _dep(user: dict = Depends(get_current_user)) -> dict:
        if permiso not in user.get("permisos", []):
            raise HTTPException(status_code=403, detail=f"Sin permiso: {permiso}")
        return user
    return _dep
