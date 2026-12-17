"""Cuadro de puntos de PSAHEM. Cada criterio solo acepta el puntaje publicado."""

import json
from decimal import Decimal, InvalidOperation

from app.general.dictamen import PoliticaDictamen, Tecnica

CLAVES = (
    "cobertura",
    "apoyo_anterior",
    "otro_pago",
    "tala",
    "plagas",
    "agua",
    "grupo",
    "anp",
    "inecc",
    "recarga",
    "acuifero",
    "certificado",
)
PERMITIDOS = {
    "cobertura": {8, 5, 3},
    "apoyo_anterior": {5, 3},
    "otro_pago": {5, 3},
    "tala": {8, 5},
    "plagas": {5, 3},
    "agua": {10, 7, 5},
    "grupo": {5, 3},
    "anp": {10, 7, 5},
    "inecc": {10, 7, 5},
    "recarga": {10, 5},
    "acuifero": {10, 5},
    "certificado": {14, 5},
}
FORMACION = {8: ("templado", Decimal(50)), 5: ("tropical", Decimal(40)), 3: ("semiarida", Decimal(40))}
MINIMOS = {"templado": Decimal(50), "tropical": Decimal(40), "semiarida": Decimal(40)}
# Tope y precio por hectárea. En cuenca alta el certificado sube ambos. En media o baja solo sube el precio.
TARIFA = {
    "alta": {True: (Decimal(450), Decimal(3600)), False: (Decimal(400), Decimal(3500))},
    "media": {True: (Decimal(300), Decimal(1700)), False: (Decimal(300), Decimal(1500))},
}


def _numero(valor) -> Decimal | None:
    if valor is None or str(valor).strip() == "":
        return None
    try:
        numero = Decimal(str(valor).strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        return None
    return numero if numero.is_finite() else None


def _visita(fila: Tecnica) -> dict:
    if not fila.visita.strip():
        return {}
    try:
        datos = json.loads(fila.visita)
    except json.JSONDecodeError as exc:
        raise ValueError("La visita del dictamen no se pudo leer") from exc
    if not isinstance(datos, dict):
        raise ValueError("La visita del dictamen no se pudo leer")
    return datos


def _zona(visita: dict) -> str:
    alta, media = _numero(visita.get("cuenca_alta")), _numero(visita.get("cuenca_media"))
    if alta is None or media is None or alta < 0 or media < 0 or alta + media > 100:
        return ""
    if Decimal(50) < alta <= 100:
        return "alta"
    if Decimal(50) < media <= 100:
        return "media"
    return ""


def _cobertura_baja(visita: dict) -> bool:
    coberturas = visita.get("coberturas")
    if not isinstance(coberturas, dict):
        return False
    for clave, minimo in MINIMOS.items():
        medida = _numero(coberturas.get(clave))
        if medida is not None and not minimo <= medida <= 100:
            return True
    return False


def cuadro(fila: Tecnica, marca: str) -> dict:
    if not fila.conceptos.strip():
        raise ValueError("Faltan los criterios del cuadro de puntos")
    try:
        crudos = json.loads(fila.conceptos)
    except json.JSONDecodeError as exc:
        raise ValueError("Los criterios del cuadro no se pudieron leer") from exc
    if not isinstance(crudos, dict) or set(crudos) != set(CLAVES):
        raise ValueError("El cuadro pide los doce criterios publicados")
    puntos: dict[str, int] = {}
    for clave in CLAVES:
        valor = crudos[clave]
        if isinstance(valor, str) and valor.isdecimal():
            valor = int(valor)
        if not isinstance(valor, int) or isinstance(valor, bool) or valor not in PERMITIDOS[clave]:
            raise ValueError("Cada criterio usa solo el puntaje publicado")
        puntos[clave] = valor
    total = sum(puntos.values())
    if total > 100:
        raise ValueError("La suma de los criterios no puede pasar de 100")
    if fila.puntuacion.strip() != str(total):
        raise ValueError("La puntuación es la suma de los criterios")
    visita = _visita(fila)
    if _cobertura_baja(visita) and marca == "factible":
        raise ValueError("La cobertura está debajo del mínimo. La marca solo puede ser No factible")
    resultado: dict = {"puntuacion": total, "criterios": puntos}
    zona = _zona(visita)
    if not zona:
        return resultado
    tope, precio = TARIFA[zona][puntos["certificado"] == 14]
    if marca == "factible" and fila.superficie is not None and fila.superficie > tope:
        raise ValueError("La superficie factible no puede superar el tope de la zona de cuenca")
    resultado["zona"] = zona
    resultado["tope"] = str(tope)
    resultado["precio"] = str(precio)
    if fila.superficie is not None:
        resultado["monto"] = str((fila.superficie * precio).quantize(Decimal("0.01")))
    return resultado


DICTAMEN = PoliticaDictamen(
    criterio="Elegibilidad: tenencia del predio. Este programa no usa el par FO-PB-501/502 como identificador.",
    gabinete=cuadro,
)
