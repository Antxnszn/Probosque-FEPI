from fastapi import FastAPI

from app.api.rutas.evaluacion import router as evaluacion_router
from app.api.rutas.sistema import router as sistema_router
from app.infraestructura.configuracion import settings

app = FastAPI(
    title=settings.nombre,
    version="0.1.0",
    description="REQ-04. Formalización contractual, asignación de insumos, dispersión financiera y seguimiento. Condiciones de firma, ministraciones y seguimiento.",
)

app.include_router(evaluacion_router)
app.include_router(sistema_router)
