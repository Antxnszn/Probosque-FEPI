"""Requisitos documentales de postulación compartidos por consulta y envío."""

import re

from app.programas.postulacion import postulacion_de


def _valor(objeto, campo, defecto=None):
    return objeto.get(campo, defecto) if isinstance(objeto, dict) else getattr(objeto, campo, defecto)


def requisitos_documentales(solicitud, personas, archivos, _documentos_convocatoria):
    tipo = _valor(solicitud, "tipo", "")
    programa = _valor(solicitud, "programa", "")
    datos = _valor(solicitud, "datos_tecnicos", {}) or {}
    personas = [p for p in personas if _valor(p, "nombre", "").strip()]
    por_papel = {_valor(p, "papel"): p for p in personas}
    resultado = []

    def identidad(persona):
        curp = str(_valor(persona, "curp", "") or "").upper().strip()
        nombre = " ".join(str(_valor(persona, c, "") or "").strip().casefold() for c in ("nombre", "primer_apellido", "segundo_apellido")).strip()
        return (curp, nombre) if nombre and re.fullmatch(r"[A-Z0-9]{18}", curp) else None

    def agregar(clave, nombre, clase, obligatorio=True, persona=None, condicion="Siempre", pendiente=False, equivalentes=()):
        papel = _valor(persona, "papel") if persona else None
        identificador = _valor(persona, "id") if persona else None
        identificacion_unica = identidad(persona) if persona else None
        ids = {identificador} if identificador else set()
        if identificacion_unica:
            ids.update(_valor(p, "id") for p in personas if identidad(p) == identificacion_unica and _valor(p, "id") is not None)
        archivo = next((a for a in archivos if (_valor(a, "clase") == clase or _valor(a, "clase") in equivalentes)
                        and (persona is None or _valor(a, "persona_id") in ids)
                        and (clase != "pedido" or _valor(a, "nombre") == nombre)), None)
        resultado.append({"clave": clave, "nombre": nombre, "persona": papel, "persona_id": identificador,
                          "condicion": condicion, "obligatorio": obligatorio, "pendiente_normativo": pendiente,
                          "cargado": archivo is not None, "archivo_nombre": _valor(archivo, "nombre") if archivo else None})

    papeles = ["titular"]
    if tipo == "nucleo_agrario":
        papeles = ["titular", "secretaria", "tesoreria"]
    if "segunda" in por_papel:
        papeles.append("segunda")
    tiene_carta = datos.get("carta_poder_activa") == "si" or ("carta_poder_activa" not in datos and any(p in por_papel for p in ("otorgante", "representante", "testigo_1", "testigo_2")))
    if tiene_carta:
        papeles += ["otorgante", "representante", "testigo_1", "testigo_2"]
        agregar("carta_poder", "Carta poder y representación", "carta_poder", condicion="Cuando se utiliza carta poder")
    identidades = set()
    for papel in papeles:
        persona = por_papel.get(papel) or {"papel": papel, "nombre": ""}
        identificacion_unica = identidad(persona) or papel
        if identificacion_unica in identidades:
            continue
        identidades.add(identificacion_unica)
        etiqueta = papel.replace("_", " ")
        agregar(f"identificacion:{papel}", f"Identificación oficial: {etiqueta}", "identificacion", persona=persona, condicion="Persona participante")
        if papel not in {"otorgante", "representante", "testigo_1", "testigo_2"}:
            agregar(f"curp:{papel}", f"CURP actualizada: {etiqueta}", "curp", persona=persona, condicion="Persona participante")
        sin_domicilio = _valor(persona, "sin_domicilio", False) or (identidad(persona) is not None and any(
            identidad(p) == identidad(persona) and _valor(p, "sin_domicilio", False) for p in personas))
        if sin_domicilio:
            agregar(f"comprobante:{papel}", f"Comprobante de domicilio: {etiqueta}", "comprobante", persona=persona, condicion="Identificación sin domicilio")

    politica = postulacion_de(programa)
    documentacion_previa = politica.admite_previos and bool(_valor(solicitud, "documentacion_en_probosque", False))
    agregar("tenencia", politica.tenencia, "tenencia", obligatorio=not documentacion_previa,
            condicion="Documentación previa vigente" if documentacion_previa else "Siempre")

    def incluir(documentos):
        for doc in documentos:
            agregar(doc.clave, doc.nombre, doc.clase or doc.clave, obligatorio=doc.obligatorio, pendiente=doc.pendiente,
                    condicion=doc.condicion)

    incluir(politica.formatos)
    if tipo == "persona_juridica":
        agregar("acta_constitutiva", "Constitución y facultades de representación", "acta_constitutiva", condicion="Persona jurídica")
    if tipo == "nucleo_agrario":
        agregar("acta_eleccion", "Acta de elección o acreditación equivalente", "acta_eleccion", condicion="Núcleo agrario")
        agregar("acta_predio", "Acta de autorización del predio", "acta_predio", condicion="Núcleo agrario")

    if politica.adicionales:
        incluir(politica.adicionales(datos))
    return resultado
