from fastapi import FastAPI

from app.api.errores import instalar
from app.api.rutas.convocatorias import router as convocatorias_router
from app.api.rutas.sistema import router as sistema_router
from app.infraestructura.configuracion import settings

app = FastAPI(
    title=settings.nombre,
    version="0.1.0",
    description="REQ-01. Publicación y consulta de convocatorias.",
)
instalar(app)
app.include_router(convocatorias_router)
app.include_router(sistema_router)
