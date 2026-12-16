"""Traducción de errores de decisión a respuestas HTTP."""

from fastapi import HTTPException

from app.general.dictamen import Ausente, Conflicto


def decidir(operacion, *args):
    try:
        return operacion(*args)
    except Ausente as exc:
        raise HTTPException(404, str(exc)) from exc
    except Conflicto as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def ejecutar(operacion, **kwargs):
    try:
        return operacion(**kwargs)
    except Ausente as exc:
        raise HTTPException(404, str(exc)) from exc
    except Conflicto as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
