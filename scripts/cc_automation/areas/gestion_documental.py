"""Comprueba los tres PDF de cierre mediante la interfaz, para cualquier programa."""
import hashlib
import io
from urllib.parse import urlparse
from pypdf import PdfReader
from cc_automation.comun.area_final import AreaFinalAutomation, ConfiguracionAreaFinal, local
from cc_automation.comun.modelos import BASE
from cc_automation.comun.registro_solicitante import api_get

PIEZAS = {'pagos': 'Expediente de pagos', 'predio': 'Expediente del predio', 'administrativo': 'Expediente administrativo'}


def verificar_documentos(runner, page, identificador):
    bd = runner.expediente_local(identificador)
    filas = api_get(page, '/archivo/solicitudes')
    candidatos = [f for f in filas if f.get('id') == identificador and f.get('programa') == runner.programa and f.get('folio') == bd.get('folio')]
    if len(candidatos) != 1 or bd.get('estado') != 'cerrada':
        raise RuntimeError('El expediente seleccionado no está cerrado o no aparece en la bandeja de archivo.')
    fila = candidatos[0]
    if fila.get('nombre_predio') not in (None, '', bd['nombre_predio']):
        raise RuntimeError('El predio de la bandeja no coincide.')
    piezas = {p.get('clave'): p for p in (fila.get('cierre') or {}).get('archivos', [])}
    runner.evidencia.resultado.update({'solicitud_id': identificador, 'estado_final': bd['estado'], 'cierre': (fila.get('cierre') or {}).get('tipo'), 'archivos': []})
    page.goto(BASE + '/tramite/archivo')
    page.get_by_role('heading', name='Expedientes del cierre', exact=True).wait_for()
    folio = bd.get('folio')
    if not folio:
        raise RuntimeError('Expediente sin folio.')
    tarjeta = page.locator('section.bloque').filter(has_text=folio)
    tarjeta.wait_for()
    if tarjeta.count() != 1:
        raise RuntimeError('La sección no es única por folio.')
    runner.evidencia.captura(page, 'bandeja_documental')
    for clave, titulo in PIEZAS.items():
        documento_id = (piezas.get(clave) or {}).get('documento_id')
        if not documento_id:
            runner.evidencia.registrar(titulo, 'BLOCKED', 'El cierre no registra este PDF.')
            continue
        control = tarjeta.locator('.compromiso').filter(has_text=titulo)
        if control.count() != 1:
            runner.evidencia.registrar(titulo, 'FAIL', 'No se encontró el control único en la interfaz.')
            continue
        ruta = f'/api/tramite/v1/solicitudes/{identificador}/archivos/{documento_id}'
        try:
            with page.expect_popup(timeout=15000) as ventana:
                with page.expect_response(lambda r: local(r.url) and r.request.method == 'GET' and urlparse(r.url).path == ruta, timeout=15000) as pending:
                    control.get_by_role('button', name='Descargar', exact=True).click()
            popup = ventana.value
            try:
                respuesta = pending.value
                if not respuesta.ok:
                    raise RuntimeError(f'HTTP {respuesta.status}')
                contenido = respuesta.body()
                if not contenido.startswith(b'%PDF-'):
                    raise ValueError('La respuesta no es PDF.')
                paginas = len(PdfReader(io.BytesIO(contenido)).pages)
                if not paginas:
                    raise ValueError('PDF vacío.')
                destino = runner.evidencia.carpeta / f'{clave}.pdf'
                destino.write_bytes(contenido)
                runner.evidencia.resultado['archivos'].append({'clave': clave, 'documento_id': documento_id, 'paginas': paginas, 'sha256': hashlib.sha256(contenido).hexdigest(), 'ruta': str(destino)})
                runner.evidencia.registrar(titulo, 'PASS', f'PDF verificado desde la interfaz: {paginas} página(s).')
            finally:
                popup.close()
        except Exception as exc:
            runner.evidencia.registrar(titulo, 'BLOCKED', f'No se completó la descarga: {exc}')
    return {x['clave'] for x in runner.evidencia.resultado['archivos']} == set(PIEZAS)


class GestionDocumentalAutomation(AreaFinalAutomation):
    def __init__(self):
        super().__init__(ConfiguracionAreaFinal('gestion_documental', 'gestion_documental', 'CC_FLUJO_DOCUMENTAL_RESULTADO'))

    def ejecutar(self, page, identificador):
        self.evidencia.resultado['persistencia_verificada'] = verificar_documentos(self, page, identificador)
        input('Presiona Enter cuando termines la revisión documental: ')
