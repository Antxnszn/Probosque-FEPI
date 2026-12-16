"""Traducción de errores de dominio y archivos a respuestas HTTP."""

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.general.errores import ArchivoDemasiadoGrande, ArchivoInvalido, Conflicto, NoEncontrado
from app.programas import ConvocatoriaInvalida


def instalar(app: FastAPI) -> None:
    @app.exception_handler(ConvocatoriaInvalida)
    async def convocatoria_invalida(_request, exc: ConvocatoriaInvalida):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(NoEncontrado)
    async def no_encontrado(_request, exc: NoEncontrado):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(Conflicto)
    async def conflicto(_request, exc: Conflicto):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(ArchivoInvalido)
    async def archivo_invalido(_request, exc: ArchivoInvalido):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(ArchivoDemasiadoGrande)
    async def archivo_grande(_request, exc: ArchivoDemasiadoGrande):
        return JSONResponse(status_code=413, content={"detail": str(exc)})
