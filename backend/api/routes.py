import io
import re
import threading
from datetime import date
from fastapi import APIRouter, Query, HTTPException, Depends
from fastapi.responses import StreamingResponse
from search.engine import buscar, obtener_por_id, listar_todos, listar_ciudades, listar_departamentos
from auth.dependencies import get_current_user, require_permission
from db.database import get_connection
import xlsxwriter

router = APIRouter()

_ingest_state: dict = {"running": False, "result": None, "error": None, "log": []}
_dedup_state:  dict = {"running": False, "result": None, "error": None}


def _ingest_worker():
    log = []
    _ingest_state["log"] = log
    try:
        from ingestion.run_ingestion import run as run_ingestion
        result = run_ingestion(log=log)
        _ingest_state.update({"running": False, "result": result, "error": None, "log": log})
    except Exception as e:
        _ingest_state.update({"running": False, "result": None, "error": str(e), "log": log})


def _dedup_worker():
    log = []
    try:
        from ingestion.dedup import run as run_dedup
        result = run_dedup(log=log)
        _dedup_state.update({"running": False, "result": result, "error": None})
    except Exception as e:
        _dedup_state.update({"running": False, "result": None, "error": str(e)})


@router.post("/dedup")
def dedup(_: dict = Depends(require_permission("sincronizar"))):
    if _dedup_state["running"]:
        return {"status": "already_running"}
    _dedup_state.update({"running": True, "result": None, "error": None})
    threading.Thread(target=_dedup_worker, daemon=True).start()
    return {"status": "started"}


@router.get("/dedup/status")
def dedup_status(_: dict = Depends(require_permission("sincronizar"))):
    return {
        "running": _dedup_state["running"],
        "result": _dedup_state["result"],
        "error":  _dedup_state["error"],
    }


@router.post("/ingest")
def ingest(_: dict = Depends(require_permission("sincronizar"))):
    if _ingest_state["running"]:
        return {"status": "already_running"}
    _ingest_state.update({"running": True, "result": None, "error": None})
    threading.Thread(target=_ingest_worker, daemon=True).start()
    return {"status": "started"}


@router.get("/ingest/status")
def ingest_status(_: dict = Depends(require_permission("sincronizar"))):
    return {
        "running": _ingest_state["running"],
        "result": _ingest_state["result"],
        "error": _ingest_state["error"],
        "log": _ingest_state["log"],
    }


@router.get("/cities")
def cities(_: dict = Depends(get_current_user)):
    return {"cities": listar_ciudades()}


@router.get("/departments")
def departments(_: dict = Depends(get_current_user)):
    return {"departments": listar_departamentos()}


@router.get("/search")
def search(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=100),
    departamento: str = Query(None),
    _: dict = Depends(require_permission("buscar")),
):
    resultados = buscar(q, limit, departamento=departamento)
    return {
        "query": q,
        "departamento": departamento,
        "total": len(resultados),
        "results": resultados,
    }


@router.get("/search/export")
def export_search(
    q: str = Query(..., min_length=1),
    departamento: str = Query(None),
    _: dict = Depends(require_permission("exportar")),
):
    resultados = buscar(q, limit=500, departamento=departamento)

    output = io.BytesIO()
    wb = xlsxwriter.Workbook(output, {"in_memory": True})
    ws = wb.add_worksheet("Resultados")

    fmt_header = wb.add_format({
        "bold": True, "bg_color": "#2A5298", "font_color": "#FFFFFF",
        "border": 1, "align": "center", "valign": "vcenter",
        "font_name": "Calibri", "font_size": 11,
    })
    fmt_par = wb.add_format({
        "bg_color": "#EBF1FB", "border": 1,
        "font_name": "Calibri", "font_size": 10, "valign": "vcenter",
    })
    fmt_impar = wb.add_format({
        "bg_color": "#FFFFFF", "border": 1,
        "font_name": "Calibri", "font_size": 10, "valign": "vcenter",
    })
    fmt_total = wb.add_format({
        "bold": True, "font_name": "Calibri", "font_size": 10,
        "top": 2, "top_color": "#2A5298",
    })

    ws.set_row(0, 22)
    for col, texto in enumerate(["Nombre", "Ciudad", "Celular", "Palabra clave de búsqueda"]):
        ws.write(0, col, texto, fmt_header)

    for i, r in enumerate(resultados):
        fmt = fmt_par if i % 2 == 0 else fmt_impar
        ws.set_row(i + 1, 18)
        ws.write(i + 1, 0, r["nombre"], fmt)
        ws.write(i + 1, 1, r["ciudad"] or "Sin especificar", fmt)
        ws.write(i + 1, 2, r["telefono"] or "No registrado", fmt)
        ws.write(i + 1, 3, q, fmt)

    fila_total = len(resultados) + 1
    ws.write(fila_total, 0, f"Total: {len(resultados)} candidatos", fmt_total)

    ws.set_column(0, 0, 36)
    ws.set_column(1, 1, 22)
    ws.set_column(2, 2, 20)
    ws.set_column(3, 3, 30)

    wb.close()
    output.seek(0)

    nombre_archivo = re.sub(r"[^\w\-]", "_", q)
    fecha_hoy = date.today().isoformat()
    filename = f"ATS_{nombre_archivo}_{fecha_hoy}.xlsx"

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/candidates")
def list_candidates(
    limit: int = Query(50, ge=1, le=100),
    _: dict = Depends(require_permission("ver_cv")),
):
    resultados = listar_todos(limit)
    return {"total": len(resultados), "results": resultados}


@router.get("/candidates/{candidato_id}")
def get_candidate(
    candidato_id: int,
    _: dict = Depends(require_permission("ver_cv")),
):
    candidato = obtener_por_id(candidato_id)
    if not candidato:
        raise HTTPException(status_code=404, detail="Candidato no encontrado")
    return candidato


@router.get("/stats")
def stats(_: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total FROM candidatos")
            total = cur.fetchone()["total"]
            cur.execute("SELECT ciudad, COUNT(*) AS n FROM candidatos GROUP BY ciudad ORDER BY n DESC")
            ciudades = {r["ciudad"]: r["n"] for r in cur.fetchall()}
            cur.execute("SELECT profesion, COUNT(*) AS n FROM candidatos GROUP BY profesion ORDER BY n DESC LIMIT 5")
            top_profesiones = [(r["profesion"], r["n"]) for r in cur.fetchall()]
    finally:
        conn.close()

    return {
        "total_cvs": total,
        "ciudades": ciudades,
        "top_profesiones": top_profesiones,
        "estado": "mysql",
    }
