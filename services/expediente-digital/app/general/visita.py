"""Validación de mediciones en el informe técnico y en minutas posteriores."""

from collections.abc import Callable
from dataclasses import dataclass
import re
from decimal import Decimal, InvalidOperation
from functools import partial

from app.general.errores import DatoInvalido


@dataclass(frozen=True)
class Tramos:
    conceptos: tuple[str, ...]
    medidas: tuple[tuple[str, int | None], ...]
    zonas: tuple[str, ...] = ()
    zona_obligatoria: bool = False
    exige_superficie: bool = False
    campo_lista: Callable[[str], tuple[str, str]] | None = None
    agrupar_en: str | None = None

    @property
    def claves(self):
        claves = {"concepto", *(medida for medida, _ in self.medidas)}
        if self.zonas:
            claves.add("zona")
        return claves


@dataclass(frozen=True)
class Visita:
    campos: dict[str, Callable]
    tramos: Tramos | None = None
    gabinete: bool = False
    comprobar: Callable | None = None
    campos_lista: tuple[str, ...] = ()

    declaracion: tuple[str, ...] = ()
    parametros: tuple[str, ...] = ()
    certificacion_solicitada: Callable[[dict], bool] | None = None
    limites_predio: tuple[Decimal, Decimal] | None = None

    def para_parametros(self, fila, medicion: dict[str, str]) -> dict:
        """Proyecta los controles de la vista previa sin enviar la identidad, archivos ni geometrías."""
        datos = fila.datos_tecnicos or {}
        campos = set(self.parametros)
        limites = None
        if self.limites_predio is not None:
            predio, poligono = self.limites_predio
            limites = {"predio": float(predio), "poligono": float(poligono)}
            campos.update(k for k in medicion if re.fullmatch(r"poligono_[0-9]+", k))
        return {
            "referencia": fila.id,
            "programa": fila.programa,
            "tipo": fila.tipo,
            "declaracion": {k: str(datos[k]) for k in self.declaracion if datos.get(k) is not None},
            "medicion": {k: v for k, v in medicion.items() if k in campos},
            "certificado": self.certificacion_solicitada(datos) if self.certificacion_solicitada else bool(fila.tiene_certificado),
            "limites": limites,
        }

    def para_lista(self, datos: dict) -> dict[str, str]:
        """Proyecta medidas simples y los tramos del propio programa, sin adjuntos."""
        campos = set(self.campos_lista)
        tramos = self.tramos
        equivalencias = {}
        if tramos and tramos.campo_lista:
            equivalencias = {c: tramos.campo_lista(c) for c in tramos.conceptos}
            campos.update(campo for _, campo in equivalencias.values())
        salida = {}
        for clave, valor in datos.items():
            if clave in campos and isinstance(valor, (str, int, float)):
                salida[clave] = str(valor)
            elif clave == "tramos" and equivalencias and isinstance(valor, list):
                presentes = []
                for parte in valor:
                    concepto = parte.get("concepto") if isinstance(parte, dict) else None
                    if not isinstance(concepto, str) or concepto not in equivalencias:
                        continue
                    presentes.append(concepto)
                    origen, destino = equivalencias[concepto]
                    medida = parte.get(origen)
                    if medida is not None and str(medida).strip():
                        salida[destino] = str(medida)
                if presentes and tramos.agrupar_en:
                    salida[tramos.agrupar_en] = ",".join(presentes)
        return salida


def numero(valor, maximo=None, entero=False):
    if isinstance(valor, bool):
        raise DatoInvalido('Valor numérico inválido')
    try:
        numero = Decimal(str(valor))
        if not numero.is_finite() or numero < 0 or (maximo is not None and numero > maximo) or (entero and numero != numero.to_integral_value()):
            raise ValueError
    except (InvalidOperation, ValueError, TypeError):
        raise DatoInvalido('Valor numérico fuera de rango')
    return str(numero)


def _hectareas(fila, clave):
    return str((fila.datos_tecnicos or {}).get(clave, '')).strip() not in ('', '0', '0.0')


porcentaje = partial(numero, maximo=100)
conteo = partial(numero, maximo=100000000, entero=True)


def texto(valor):
    if not isinstance(valor, str) or len(valor) > 4000:
        raise DatoInvalido("Texto inválido")
    return valor


def opcion(valor, opciones=("si", "no", "no_aplica", "sin_determinar")):
    if valor not in opciones:
        raise DatoInvalido("Selecciona una opción válida")
    return valor


def _tramos(esquema: Tramos, valor, fila):
    if not isinstance(valor, list) or len(valor) > 9:
        raise DatoInvalido("La medición por tipo de terreno es inválida")
    vistos = set()
    limpio = []
    for tramo in valor:
        if not isinstance(tramo, dict) or set(tramo) - esquema.claves:
            raise DatoInvalido('La medición por tipo de terreno es inválida')
        concepto, zona = tramo.get('concepto'), tramo.get('zona')
        if not isinstance(concepto, str) or (zona is not None and not isinstance(zona, str)):
            raise DatoInvalido("La medición por tipo de terreno es inválida")
        if concepto not in esquema.conceptos or (concepto, zona) in vistos or (esquema.zona_obligatoria and zona not in esquema.zonas) or (zona not in (None, '') and zona not in esquema.zonas):
            raise DatoInvalido('La medición por tipo de terreno es inválida')
        if esquema.exige_superficie and not _hectareas(fila, concepto):
            raise DatoInvalido('La sobrevivencia corresponde a preservación o mantenimiento')
        vistos.add((concepto, zona))
        item = {'concepto': concepto}
        if zona not in (None, ''):
            item['zona'] = zona
        for medida, maximo in esquema.medidas:
            if tramo.get(medida) not in (None, ''):
                item[medida] = numero(tramo[medida], maximo)
        limpio.append(item)
    return limpio


def inventario(valor, pieza):
    if not isinstance(valor, list) or len(valor) > 30:
        raise DatoInvalido("La medición por especie es inválida")
    limpio = []
    for fila in valor:
        if not isinstance(fila, dict):
            raise DatoInvalido("La medición por especie es inválida")
        especie = " ".join(str(fila.get("especie") or "").split())
        if len(especie) > 120:
            raise DatoInvalido("El nombre de la especie es demasiado largo")
        if especie:
            limpio.append(pieza(especie, fila))
    return limpio


def validar_medicion(politica: Visita, fila, datos: dict, *, finalizado: bool, fecha=None, hoy=None):
    admitidos = set(politica.campos)
    if politica.tramos:
        admitidos.add("tramos")
    if set(datos) - admitidos:
        raise DatoInvalido("Hay campos que no corresponden al programa")
    if politica.gabinete and fecha:
        raise DatoInvalido("Manejo Forestal Sustentable utiliza revisión de gabinete")
    if fecha and fecha > hoy:
        raise DatoInvalido("La fecha efectiva no puede ser futura")
    resultado = {}
    for clave, valor in datos.items():
        if valor is None or valor == "":
            continue
        if clave == "tramos":
            resultado[clave] = _tramos(politica.tramos, valor, fila)
        else:
            resultado[clave] = politica.campos[clave](valor)
    if politica.comprobar:
        politica.comprobar(fila, resultado, finalizado)
    if "sobrevivencia" in resultado and not any(_hectareas(fila, clave) for clave in politica.tramos.conceptos):
        raise DatoInvalido("La sobrevivencia corresponde a preservación o mantenimiento")
    return resultado
