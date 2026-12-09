"""Datos y presentación preliminar de la Solicitud Única FO-PB-501."""

import textwrap

from app.acuse import PROGRAMAS, _ensamblar, _escapar
from app.modelos import Solicitud
from app.plantillas_501 import AVISO, TITULO

TIPOS = {"persona_fisica": "Persona física", "persona_juridica": "Persona jurídica", "nucleo_agrario": "Núcleo agrario"}
ETIQUETAS = {"propietario": "Propietario", "poseedor": "Poseedor", "otro": "Otro", "sociedad": "Sociedad", "nucleo_agrario": "Núcleo agrario"}
GRUPOS = {"mujeres_pueblos_indigenas": "Grupos de mujeres y/o pueblos indígenas", "afromexicanas": "Personas afromexicanas", "enfermedades_cronicas": "Personas con enfermedades crónico degenerativas", "victimas": "Víctimas u ofendidas", "repatriadas": "Repatriadas", "cuidadoras": "Mujeres cuidadoras de hijas e hijos de mujeres privadas de su libertad", "ninguno": "Ninguno"}
PAPELES = {"titular": "Persona solicitante / Presidente(a)", "denominacion": "Denominación o razón social", "segunda": "Segunda persona beneficiaria", "secretaria": "Secretaría", "tesoreria": "Tesorería", "apoderado": "Apoderado", "presidencia": "Presidencia", "otorgante": "Otorgante", "representante": "Representante", "testigo_1": "Testigo 1", "testigo_2": "Testigo 2"}

# Etiquetas del formulario vigente; no se infieren conceptos de la plantilla histórica.
TECNICOS = {
    "PSA": [("superficie_estatal", "Superficie a incorporar a la convocatoria estatal (ha)"), ("anio_convenio", "Año de convenio"), ("superficie_conafor", "Superficie CONAFOR (ha)"), ("observaciones", "Observaciones")],
    "RHF": [("superficie_total", "Superficie total a incorporar (ha)"), ("modalidad_uno", "Restauración Forestal Integral, modalidad uno (ha)"), ("modalidad_dos", "Modalidad dos (ha)"), ("bosques_agua", "Bosques de Agua (ha)"), ("preservacion_2023", "Preservación 2023 (ha)"), ("preservacion_2024", "Preservación 2024 (ha)"), ("preservacion_2025", "Preservación 2025 (ha)")],
    "CC": [("superficie_total", "Superficie total a incorporar (ha)"), ("maderable", "Plantación forestal comercial maderable (ha)"), ("navideno", "Navideña (ha)"), ("reforestacion", "Reforestación (ha)")],
    "PS": [("superficie_total", "Superficie total a incorporar (ha)"), ("comercial", "Plantación forestal comercial (ha)"), ("maderable", "Maderable (ha)"), ("navideno", "Navideño (ha)"), ("agave", "Agave (ha)"), ("celulosico", "Celulósico (ha)"), ("dendroenergeticos", "Dendroenergéticos (ha)"), ("follaje", "Follaje (ha)"), ("biocombustible", "Biocombustible (ha)"), ("agroforestal", "Agroforestal (ha)"), ("otros", "Otros (ha)"), ("mantenimiento_2023", "Mantenimiento 2023 (ha)"), ("mantenimiento_2024", "Mantenimiento 2024 (ha)"), ("mantenimiento_2025", "Mantenimiento 2025 (ha)"), ("anio_establecimiento", "Año de establecimiento"), ("superficie_navidad", "Superficie navideña solicitada (ha)"), ("otro_programa", "Beneficio de otro programa"), ("otro_programa_donde", "Otro programa: dónde")],
    "MFS": [("etf_maderable", "Estudio técnico forestal maderable"), ("etf_no_maderable", "Estudio técnico forestal no maderable"), ("recursos_no_maderable", "Recursos no maderables a aprovechar"), ("etf_pmf", "PMF combinado"), ("recursos_pmf", "Recursos PMF a aprovechar"), ("etf_uma", "Unidades para la Conservación de la Vida Silvestre"), ("recursos_uma", "Recursos UMA a aprovechar"), ("etf_dtu", "Documento Técnico Unificado"), ("etf_informe", "Informe preventivo"), ("recursos_informe", "Recursos del informe a aprovechar"), ("prestador_nombre", "Prestador de servicios forestales"), ("registro_libro", "Registro Forestal Nacional: libro"), ("registro_tipo", "Registro Forestal Nacional: tipo"), ("registro_volumen", "Registro Forestal Nacional: volumen"), ("registro_numero", "Registro Forestal Nacional: número"), ("registro_anio", "Registro Forestal Nacional: año"), ("prestador_domicilio", "Domicilio del prestador"), ("prestador_telefono", "Teléfono del prestador"), ("prestador_correo", "Correo del prestador"), ("fsc_grupal", "Certificación FSC de manejo forestal grupal"), ("fsc_cadena", "Certificación FSC de cadena de custodia"), ("fsc_mantenimiento_grupal", "Mantenimiento FSC de manejo grupal"), ("fsc_mantenimiento_cadena", "Mantenimiento FSC de cadena de custodia"), ("fsc_ecosistemicos", "Declaración de servicios ecosistémicos")],
}
MARCAS = {"otro_programa", "etf_maderable", "etf_no_maderable", "etf_pmf", "etf_uma", "etf_dtu", "etf_informe", "fsc_grupal", "fsc_cadena", "fsc_mantenimiento_grupal", "fsc_mantenimiento_cadena", "fsc_ecosistemicos"}


def extraer_datos(fila: Solicitud) -> dict:
    """Extrae los valores almacenados sin añadir datos no proporcionados."""
    personas = [(PAPELES.get(p.papel, p.papel.replace('_', ' ')), ' '.join(x for x in (p.nombre, p.primer_apellido, p.segundo_apellido) if x)) for p in sorted(fila.personas, key=lambda p: (p.papel, p.id or 0)) if not p.papel.startswith('anterior_')]
    return {
        "programa": fila.programa or "", "tipo": fila.tipo or "", "etiqueta": fila.etiqueta or "",
        "grupos": (fila.grupo or "").split(','), "personas": personas,
        "predio": fila.nombre_predio or "", "municipio": fila.municipio or "", "localidad": fila.localidad or "",
        "superficie": str(fila.superficie_ha) if fila.wkt and fila.superficie_ha is not None else "",
        "programa_manejo": fila.programa_manejo, "tiene_certificado": fila.tiene_certificado,
        "tipo_certificado": fila.tipo_certificado or "", "documentacion": fila.documentacion_en_probosque,
        "declaratoria": fila.declaratoria_sin_litigio, "aviso_privacidad": fila.aviso_privacidad,
        "refrendos": [r.folio for r in sorted(fila.refrendos, key=lambda r: r.anio) if r.folio],
        "tecnicos": dict(fila.datos_tecnicos or {}),
    }


class Paginas:
    """Dibuja tablas sin cortar filas y agrega páginas cuando hace falta."""
    def __init__(self, titulo: str = TITULO, aviso: str = AVISO, nota: str = "Referencia histórica 2019; no es el formato oficial vigente."):
        self.titulo = titulo
        self.aviso = aviso
        self.nota = nota
        self.paginas = []
        self.nueva()

    def nueva(self):
        self.comandos = []
        self.paginas.append(self.comandos)
        self.y = 750
        self.texto(45, self.y, self.titulo, 11)
        self.y -= 16
        if self.aviso:
            self.texto(45, self.y, self.aviso, 9)
            self.y -= 16
        if self.nota:
            self.texto(45, self.y, self.nota, 8)
            self.y -= 16
        self.y -= 6

    def texto(self, x, y, texto, tam=9):
        self.comandos.append(f'BT /F1 {tam} Tf 1 0 0 1 {x} {y} Tm ({_escapar(str(texto))}) Tj ET')

    def asegurar(self, alto):
        if self.y - alto < 55:
            self.nueva()

    def seccion(self, titulo):
        self.asegurar(38)
        self.comandos.append(f'0.90 g 45 {self.y - 17} 522 20 re f 0 g')
        self.texto(50, self.y - 12, titulo, 10)
        self.y -= 24

    def fila(self, etiqueta, valor=''):
        lineas = textwrap.wrap(str(valor or ''), width=35, break_long_words=True, break_on_hyphens=False) or ['']
        etiquetas = textwrap.wrap(etiqueta, width=19, break_long_words=True, break_on_hyphens=False) or ['']
        # Filas largas se dividen en fragmentos con márgenes seguros.
        while lineas or etiquetas:
            izq, der = etiquetas[:42], lineas[:42]
            etiquetas, lineas = etiquetas[42:], lineas[42:]
            alto = max(len(izq), len(der), 1) * 12 + 8
            self.asegurar(alto)
            self.comandos.append(f'45 {self.y - alto} 522 {alto} re S 225 {self.y} m 225 {self.y - alto} l S')
            for i, linea in enumerate(izq): self.texto(50, self.y - 13 - i * 12, linea)
            for i, linea in enumerate(der): self.texto(230, self.y - 13 - i * 12, linea)
            self.y -= alto

    def casilla(self, etiqueta, marcada):
        lineas = textwrap.wrap(etiqueta, width=65, break_long_words=True) or ['']
        alto = max(18, len(lineas) * 12 + 5)
        self.asegurar(alto)
        self.comandos.append(f'50 {self.y - 12} 9 9 re S')
        if marcada: self.texto(51, self.y - 11, 'X', 9)
        for i, linea in enumerate(lineas): self.texto(65, self.y - 11 - i * 12, linea)
        self.y -= alto

    def resultado(self):
        for i, pagina in enumerate(self.paginas, 1):
            pagina.append(f'BT /F1 8 Tf 1 0 0 1 480 35 Tm (P\u00e1gina {i} de {len(self.paginas)}) Tj ET')
        flujos = ['\n'.join(p).encode('latin-1', errors='replace') for p in self.paginas]
        fuente = 3 + 2 * len(flujos)
        objetos = [b'<< /Type /Catalog /Pages 2 0 R >>', f"<< /Type /Pages /Kids [{' '.join(f'{3 + 2*i} 0 R' for i in range(len(flujos)))}] /Count {len(flujos)} >>".encode()]
        for i, flujo in enumerate(flujos):
            contenido = 4 + 2*i
            objetos.extend([f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {contenido} 0 R /Resources << /Font << /F1 {fuente} 0 R >> >> >>'.encode(), b'<< /Length %d >>\nstream\n' % len(flujo) + flujo + b'\nendstream'])
        objetos.append(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')
        return _ensamblar(objetos)


def nombre_de_quien_solicita(datos: dict) -> str:
    for papel, nombre in datos["personas"]:
        if papel.startswith("Persona solicitante"):
            return nombre
    return datos["personas"][0][1] if datos["personas"] else ""


def cuerpo_501(pdf: Paginas, datos: dict) -> None:
    pdf.seccion('Programa solicitado')
    for clave, nombre in PROGRAMAS.items(): pdf.casilla(nombre, datos['programa'] == clave)
    pdf.fila('Folio de refrendo o mantenimiento', ', '.join(datos['refrendos']))
    pdf.seccion('I. Datos generales de la persona solicitante')
    pdf.fila('Tipo de solicitante', TIPOS.get(datos['tipo'], datos['tipo']))
    pdf.fila('Categoría', ETIQUETAS.get(datos['etiqueta'], datos['etiqueta']))
    for papel, nombre in datos['personas']: pdf.fila(papel, nombre)
    if not datos['personas']: pdf.fila('Persona solicitante')
    for clave, nombre in GRUPOS.items(): pdf.casilla(nombre, clave in datos['grupos'])
    pdf.seccion('II. Datos generales del predio')
    for etiqueta, clave in [('Nombre del predio', 'predio'), ('Municipio', 'municipio'), ('Población o localidad', 'localidad'), ('Superficie calculada (ha)', 'superficie'), ('Tipo de certificado', 'tipo_certificado')]: pdf.fila(etiqueta, datos[clave])
    for etiqueta, clave in [('Predio con PMF vigente', 'programa_manejo'), ('Certificado', 'tiene_certificado')]:
        valor = datos[clave]
        pdf.fila(etiqueta, '[X] Sí    [ ] No' if valor is True else '[ ] Sí    [X] No' if valor is False else '[ ] Sí    [ ] No')
    pdf.seccion('III. Datos técnicos')
    pdf.fila('Programa', PROGRAMAS.get(datos['programa'], datos['programa']))
    for clave, etiqueta in TECNICOS.get(datos['programa'], []):
        valor = datos['tecnicos'].get(clave, '')
        pdf.fila(etiqueta, ('[X] Sí' if valor == 'si' else '[ ] Sí') if clave in MARCAS else valor)
    pdf.seccion('IV. Declaraciones y documentación')
    for etiqueta, clave in [('Documentación en PROBOSQUE', 'documentacion'), ('Declaratoria sin litigio aceptada', 'declaratoria'), ('Aviso de privacidad aceptado', 'aviso_privacidad')]:
        valor = datos[clave]
        pdf.fila(etiqueta, '[X] Sí    [ ] No' if valor is True else '[ ] Sí    [X] No' if valor is False else '[ ] Sí    [ ] No')


def renderizar_501(datos: dict) -> bytes:
    pdf = Paginas()
    cuerpo_501(pdf, datos)
    pdf.seccion('Espacios de firma')
    pdf.fila('Nombre, cargo y firma')
    pdf.fila('Nombre, cargo y firma')
    pdf.fila('Nombre, cargo y firma')
    pdf.fila('Nombre, firma y sello de quien recibe')
    return pdf.resultado()


def renderizar_501_llenado(datos: dict, firma: str) -> bytes:
    variante = "B" if datos.get("programa") == "MFS" else "A"
    titulo = "FO-PB-501 B. Manejo Forestal Sustentable" if variante == "B" else "FO-PB-501 A. Solicitud única"
    pdf = Paginas(titulo=titulo, aviso="", nota="")
    cuerpo_501(pdf, datos)
    pdf.seccion('Firma de quien solicita')
    pdf.fila('Nombre', nombre_de_quien_solicita(datos))
    pdf.fila('Firma electrónica', firma)
    pdf.fila('Esta clave es la firma de quien solicita durante todo el trámite.')
    pdf.fila('Nombre, firma y sello de quien recibe')
    return pdf.resultado()
