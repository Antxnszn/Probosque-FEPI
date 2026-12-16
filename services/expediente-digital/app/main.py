from fastapi import FastAPI

from app.api.errores import instalar
from app.api.rutas.cierre import router as cierre_router
from app.api.rutas.comite import router as comite_router
from app.api.rutas.dictamenes import router as dictamenes_router
from app.api.rutas.entregas import router as entregas_router
from app.api.rutas.formalizacion import router as formalizacion_router
from app.api.rutas.pedidos import router as pedidos_router
from app.api.rutas.presupuesto import router as presupuesto_router
from app.api.rutas.reintegro import router as reintegro_router
from app.api.rutas.seguimiento import router as seguimiento_router
from app.api.rutas.catalogos import router as catalogos_router
from app.api.rutas.sistema import router as sistema_router
from app.api.rutas.solicitudes import router as solicitudes_router
from app.infraestructura.clientes.http import trazar
from app.infraestructura.configuracion import settings

app = FastAPI(
    title=settings.nombre,
    version="0.1.0",
    description="REQ-02. Postulación, registro de solicitud y expediente digital.",
)
app.middleware("http")(trazar)
instalar(app)
app.include_router(solicitudes_router)
app.include_router(comite_router)
app.include_router(dictamenes_router)
app.include_router(formalizacion_router)
app.include_router(entregas_router)
app.include_router(pedidos_router)
app.include_router(seguimiento_router)
app.include_router(cierre_router)
app.include_router(presupuesto_router)
app.include_router(reintegro_router)
app.include_router(sistema_router)
app.include_router(catalogos_router)
