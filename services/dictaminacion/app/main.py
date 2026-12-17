from fastapi import FastAPI

from app.api.rutas.comisiones import router as comisiones_router
from app.api.rutas.dictamenes import router as dictamenes_router
from app.api.rutas.evaluacion import router as evaluacion_router
from app.api.rutas.resoluciones import router as resoluciones_router
from app.api.rutas.sistema import router as sistema_router
from app.infraestructura.configuracion import settings

app = FastAPI(
    title=settings.nombre,
    version="0.1.0",
    description="REQ-03. Evaluación integral, dictaminación y asignación colegiada. Dictámenes, sesiones, resoluciones y publicación de listas.",
)

app.include_router(evaluacion_router)
app.include_router(dictamenes_router)
app.include_router(resoluciones_router)
app.include_router(comisiones_router)
app.include_router(sistema_router)
