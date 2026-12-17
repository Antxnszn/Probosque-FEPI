"""Catálogos y precondiciones observadas al preparar y enviar el expediente."""

from datetime import date

from app.general.errores import DatoInvalido
from app.programas.postulacion import DEPENDE_DE, MARCAS_TECNICAS, TECNICOS

DELEGACIONES = {
    "Toluca",
    "Naucalpan",
    "Texcoco",
    "Tejupilco",
    "Atlacomulco",
    "Coatepec Harinas",
    "Valle de Bravo",
    "Amecameca",
    "Jilotepec",
}

TIPOS = {"persona_fisica", "persona_juridica", "nucleo_agrario"}
IDENTIFICACIONES = {"ine", "pasaporte", "otra"}
ESTADOS_CIVILES = {"Soltero(a)", "Casado(a)", "Unión libre", "Divorciado(a)", "Viudo(a)", "Separado(a)"}
GRADOS_ESTUDIO = {"Sin escolaridad", "Primaria", "Secundaria", "Preparatoria", "Técnico", "Licenciatura", "Posgrado"}
PAPELES = {
    "titular",
    "segunda",
    "denominacion",
    "apoderado",
    "presidencia",
    "secretaria",
    "tesoreria",
    "otorgante",
    "representante",
    "testigo_1",
    "testigo_2",
}
CARTA = {"otorgante", "representante", "testigo_1", "testigo_2"}
OBLIGADOS = {
    "persona_fisica": {"titular"},
    "persona_juridica": {"titular"},
    "nucleo_agrario": {"titular", "secretaria", "tesoreria"},
}
ETIQUETAS = {"", "propietario", "poseedor", "nucleo_agrario", "sociedad", "otro"}
GRUPOS = {
    "",
    "mujeres_pueblos_indigenas",
    "afromexicanas",
    "enfermedades_cronicas",
    "victimas",
    "repatriadas",
    "cuidadoras",
    "ninguno",
}
ANIOS_REFRENDO = {2023, 2024, 2025}
EDAD_MINIMA = 18
MENSAJE_MENOR_DE_EDAD = f"La persona debe tener {EDAD_MINIMA} años cumplidos"


def edad_cumplida(nacimiento: date, hoy: date) -> int:
    """Años cumplidos, no una resta de años."""
    return hoy.year - nacimiento.year - ((hoy.month, hoy.day) < (nacimiento.month, nacimiento.day))


def validar_nacimiento(nacimiento: date | None, papel: str, hoy: date | None = None) -> None:
    """Rechaza fechas futuras y personas menores de edad.

    La denominación de una persona jurídica no representa a una persona física.
    """
    if nacimiento is None or papel == "denominacion":
        return
    referencia = hoy or date.today()
    if nacimiento > referencia:
        raise DatoInvalido("La fecha de nacimiento no puede ser futura")
    if edad_cumplida(nacimiento, referencia) < EDAD_MINIMA:
        raise DatoInvalido(MENSAJE_MENOR_DE_EDAD)


def _grupos_validos(valor: str, exigir: bool) -> bool:
    partes = [parte for parte in valor.split(",") if parte]
    if not partes:
        return not exigir
    if "ninguno" in partes and len(partes) > 1:
        return False
    return all(parte in GRUPOS for parte in partes)


def validar_solicitud(cuerpo) -> None:
    if cuerpo.tipo not in TIPOS:
        raise DatoInvalido("El tipo de solicitante no existe")
    if cuerpo.delegacion not in DELEGACIONES:
        raise DatoInvalido("La delegación tiene que ser una de las nueve")
    if cuerpo.etiqueta not in ETIQUETAS:
        raise DatoInvalido("La etiqueta del formato no existe")
    if not _grupos_validos(cuerpo.grupo, exigir=False):
        raise DatoInvalido("El grupo de quien solicita no existe")
    for refrendo in cuerpo.refrendos:
        if refrendo.anio not in ANIOS_REFRENDO:
            raise DatoInvalido("El refrendo solo puede ser de 2023, 2024 o 2025")


# El borrador admite la unión histórica de campos. La política del programa solo lee los suyos.
CLAVES_TECNICAS = {"carta_poder_activa"} | {clave for campos in TECNICOS.values() for clave, _ in campos}


def datos_tecnicos(datos: dict) -> dict[str, str]:
    limpio: dict[str, str] = {}
    for clave in CLAVES_TECNICAS:
        valor = datos.get(clave, "")
        if not isinstance(valor, str):
            continue
        valor = " ".join(valor.split())[:400]
        if clave in MARCAS_TECNICAS:
            valor = "si" if valor == "si" else ""
        if valor:
            limpio[clave] = valor
    for texto, marca in DEPENDE_DE.items():
        if limpio.get(marca) != "si":
            limpio.pop(texto, None)
    return limpio


def identidad_cambiada(anterior, nueva) -> bool:
    def valor(obj, campo):
        return str((obj.get(campo) if isinstance(obj, dict) else getattr(obj, campo, "")) or "").strip().casefold()
    return any(valor(anterior, campo) != valor(nueva, campo) for campo in ("nombre", "primer_apellido", "segundo_apellido", "curp"))


def personas_validas(personas, hoy: date | None = None):
    vistos = set()
    for persona in personas:
        if persona.papel not in PAPELES:
            raise DatoInvalido("El papel de la persona no existe")
        if persona.papel in vistos:
            raise DatoInvalido("Ese papel ya está en la solicitud")
        nombre = persona.nombre.strip()
        if not nombre:
            continue
        validar_nacimiento(persona.fecha_nacimiento, persona.papel, hoy)
        vistos.add(persona.papel)
        if persona.tipo_identificacion and persona.tipo_identificacion not in IDENTIFICACIONES:
            raise DatoInvalido("La identificación es INE, pasaporte u otra oficial con fotografía")
        if persona.estado_civil.strip() and persona.estado_civil.strip() not in ESTADOS_CIVILES:
            raise DatoInvalido("El estado civil se elige de la lista")
        if persona.grado_estudios.strip() and persona.grado_estudios.strip() not in GRADOS_ESTUDIO:
            raise DatoInvalido("El grado de estudios se elige de la lista")
        yield persona, nombre


def validar_participacion(fila) -> None:
    papeles = {persona.papel: persona for persona in fila.personas}
    faltan = OBLIGADOS[fila.tipo] - set(papeles)
    if faltan:
        raise DatoInvalido("Faltan personas de la solicitud")
    segunda = papeles.get("segunda")
    if fila.tipo == "nucleo_agrario" and segunda is not None and segunda.nombre.strip():
        oficiales = {papeles[papel].nombre.strip().lower() for papel in ("titular", "secretaria", "tesoreria") if papel in papeles}
        if segunda.nombre.strip().lower() not in oficiales:
            raise DatoInvalido(
                "En un núcleo agrario la segunda persona beneficiaria es del comisariado",
            )
    carta = CARTA & set(papeles) if (fila.datos_tecnicos or {}).get("carta_poder_activa", "si") == "si" else set()
    if (carta or (fila.datos_tecnicos or {}).get("carta_poder_activa") == "si") and carta != CARTA:
        raise DatoInvalido("La carta poder necesita otorgante, apoderado y dos testigos")


def validar_envio(fila, requisitos: list[dict]) -> None:
    faltantes = [item["nombre"] for item in requisitos if item["obligatorio"] and not item["cargado"]]
    if faltantes:
        raise DatoInvalido("Faltan documentos: " + ", ".join(faltantes))
    if not fila.wkt:
        raise DatoInvalido("Falta dibujar el predio")
    if not fila.nombre_predio.strip():
        raise DatoInvalido("Falta el nombre del predio")
    if fila.etiqueta not in ETIQUETAS or not fila.etiqueta:
        raise DatoInvalido("Falta la etiqueta del formato")
    if not _grupos_validos(fila.grupo, exigir=True):
        raise DatoInvalido("Falta el grupo de quien solicita")
    if not fila.declaratoria_sin_litigio:
        raise DatoInvalido("Falta la declaratoria de que no hay litigio ni condicionante")
    if not fila.aviso_privacidad:
        raise DatoInvalido("Falta aceptar el aviso de privacidad")
