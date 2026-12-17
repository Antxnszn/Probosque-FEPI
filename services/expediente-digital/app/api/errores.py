"""Manejo HTTP de los errores de dominio del expediente."""

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.general.errores import ArchivoDemasiadoGrande, Conflicto, DatoInvalido, NoEncontrado, RespuestaInvalida, SinPermiso


def instalar(app: FastAPI) -> None:
    @app.exception_handler(DatoInvalido)
    async def dato_invalido(_request, exc: DatoInvalido):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(Conflicto)
    async def conflicto(_request, exc: Conflicto):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(SinPermiso)
    async def sin_permiso(_request, exc: SinPermiso):
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @app.exception_handler(NoEncontrado)
    async def no_encontrado(_request, exc: NoEncontrado):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ArchivoDemasiadoGrande)
    async def archivo_grande(_request, exc: ArchivoDemasiadoGrande):
        return JSONResponse(status_code=413, content={"detail": str(exc)})

    @app.exception_handler(RespuestaInvalida)
    async def respuesta_invalida(_request, exc: RespuestaInvalida):
        return JSONResponse(status_code=502, content={"detail": str(exc)})
