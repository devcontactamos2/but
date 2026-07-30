import requests
from fastapi import APIRouter, HTTPException, Depends
from auth.dependencies import get_current_user

router = APIRouter()

_HUNTY_BASE    = "https://api.hunty.cloud"
_HUNTY_KEY     = "ak_6b2846aafd26bea3148d5a800c4e0d67a2ddd48d31bd6c4e12cd1b8d7ad73c4c"
_HUNTY_COMPANY = "155e5fbf-d200-43d6-9655-f3a23e2825ab"

_HEADERS = {
    "x-auth-api-key": _HUNTY_KEY,
    "Accept": "application/json",
}

# Mapas de traducción para la UI
STATUS_LABEL = {
    "SAVED":     "Guardada",
    "PUBLISHED": "Publicada",
    "PAUSED":    "Pausada",
    "CLOSED":    "Cerrada",
    "ARCHIVED":  "Archivada",
}

MODALITY_LABEL = {
    "ON_SITE": "Presencial",
    "REMOTE":  "Remoto",
    "HYBRID":  "Híbrido",
}


def _normalizar_vacante(v: dict) -> dict:
    status_code = (v.get("status") or {}).get("code", "")
    return {
        "id":           v.get("id", ""),
        "shortCode":    v.get("shortCode", ""),
        "name":         v.get("name", "Sin nombre"),
        "status":       status_code,
        "statusLabel":  STATUS_LABEL.get(status_code, status_code),
        "workModality": v.get("workModality", ""),
        "modalityLabel": MODALITY_LABEL.get(v.get("workModality", ""), v.get("workModality", "")),
        "visibility":   v.get("visibility", ""),
        "maxCandidates": v.get("maxCandidates", 0),
        "countries":    v.get("countries", []),
        "jobDescription":     v.get("jobDescription", ""),
        "jobDescriptionHtml": v.get("jobDescriptionHtml", ""),
        "requirements":       v.get("requirements", ""),
        "requirementsHtml":   v.get("requirementsHtml", ""),
        "createdAt":    v.get("createdAt", ""),
        "updatedAt":    v.get("updatedAt", ""),
    }


@router.get("")
def listar_vacantes(_: dict = Depends(get_current_user)):
    url = f"{_HUNTY_BASE}/v2/vacancies/company/{_HUNTY_COMPANY}"
    try:
        resp = requests.get(url, headers=_HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        vacantes = [_normalizar_vacante(v) for v in data.get("data", [])]
        return {
            "vacantes": vacantes,
            "total": data.get("meta", {}).get("total", len(vacantes)),
        }
    except requests.HTTPError as e:
        raise HTTPException(
            status_code=502,
            detail=f"Error Hunty API {e.response.status_code}: {e.response.text[:200]}",
        )
    except requests.ConnectionError as e:
        msg = "No se pudo conectar con la API de Hunty (api.hunty.cloud)"
        if "EOF" in str(e) or "SSL" in str(e):
            msg += " — el servidor rechaza la conexión SSL desde esta red. Verifica que la IP del servidor esté autorizada en Hunty."
        raise HTTPException(status_code=502, detail=msg)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
