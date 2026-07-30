import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from api.routes import router
from api.auth_routes import router as auth_router
from api.usuarios_routes import router as usuarios_router
from api.paquetes_routes import router as paquetes_router
from api.vacantes_routes import router as vacantes_router

app = FastAPI(
    title="ATS - Sistema de Hojas de Vida",
    description="API para búsqueda y consulta de hojas de vida",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inicializar tablas de autenticación al arrancar
@app.on_event("startup")
def startup():
    try:
        from db.setup_auth import run as setup_auth
        setup_auth()
    except Exception as e:
        print(f"[WARN] setup_auth falló: {e}", flush=True)


app.include_router(auth_router, prefix="/api/auth")
app.include_router(usuarios_router, prefix="/api/usuarios")
app.include_router(paquetes_router,  prefix="/api/paquetes")
app.include_router(vacantes_router,  prefix="/api/vacantes")
app.include_router(router, prefix="/api")

frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/css", StaticFiles(directory=os.path.join(frontend_path, "css")), name="css")
    app.mount("/js",  StaticFiles(directory=os.path.join(frontend_path, "js")),  name="js")
    app.mount("/img", StaticFiles(directory=os.path.join(frontend_path, "img")), name="img")

    @app.get("/", response_class=FileResponse)
    def index():
        return os.path.join(frontend_path, "index.html")

    @app.get("/login", response_class=FileResponse)
    def login_page():
        return os.path.join(frontend_path, "login.html")

    @app.get("/usuarios", response_class=FileResponse)
    def usuarios_page():
        return os.path.join(frontend_path, "usuarios.html")

    @app.get("/paquetes", response_class=FileResponse)
    def paquetes_page():
        return os.path.join(frontend_path, "paquetes.html")

    @app.get("/vacantes", response_class=FileResponse)
    def vacantes_page():
        return os.path.join(frontend_path, "vacantes.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
