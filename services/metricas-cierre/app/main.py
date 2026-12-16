from fastapi import FastAPI

from app.api.rutas.evaluacion import router as evaluacion_router
from app.api.rutas.sistema import router as sistema_router
from app.infraestructura.configuracion import settings

app = FastAPI(
    title=settings.nombre,
    version="0.1.0",
    description="REQ-05. Métricas de desempeño y cierre del programa. Indicadores por programa y evaluación del cierre por lote.",
)

app.include_router(evaluacion_router)
app.include_router(sistema_router)
