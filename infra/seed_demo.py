"""Carga datos ficticios únicamente mediante el orquestador de la instancia aislada."""

import json
import os
import sys
import time
from datetime import date, timedelta

import httpx

if os.getenv('FEPI_DEMO_AISLADA') != 'probosque-demo-aislado':
    sys.exit('La carga solo puede ejecutarse desde el servicio seed del Compose aislado.')

BASE = 'http://orquestador:8010/api/tramite/v1'
PASSWORD = 'DemoLocal2026!'
PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')
DELEGACIONES = ('Toluca', 'Naucalpan', 'Texcoco', 'Tejupilco', 'Atlacomulco', 'Coatepec Harinas', 'Valle de Bravo', 'Amecameca', 'Jilotepec')
PUESTOS = ('convocatorias', 'coordinacion_delegaciones', 'unidad_juridica', 'area_tecnica', 'comite', 'administracion_finanzas', 'seguimiento', 'gestion_documental', 'uippe', 'fiduciaria', 'organo_control')
FALLOS = []
cliente = httpx.Client(base_url=BASE, timeout=40)


def pdf():
    contenido = b'BT /F1 16 Tf 45 740 Td (DOCUMENTO FICTICIO DE PRUEBA) Tj ET'
    objetos = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
               b'<< /Length %d >>\nstream\n' % len(contenido) + contenido + b'\nendstream']
    salida = b'%PDF-1.4\n'; offsets = [0]
    for numero, objeto in enumerate(objetos, 1):
        offsets.append(len(salida)); salida += f'{numero} 0 obj\n'.encode() + objeto + b'\nendobj\n'
    xref = len(salida); salida += f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode()
    salida += b''.join(f'{offset:010d} 00000 n \n'.encode() for offset in offsets[1:])
    return salida + f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()


PDF = pdf()


def llamada(metodo, ruta, token=None, **kwargs):
    headers = {'Authorization': f'Bearer {token}'} if token else {}
    r = cliente.request(metodo, ruta, headers=headers, **kwargs)
    if r.status_code >= 400:
        raise RuntimeError(f'{metodo} {ruta}: {r.status_code} {r.text[:300]}')
    return r.json() if 'application/json' in r.headers.get('content-type', '') else r.content


def login(correo, clase):
    return llamada('POST', '/sesion', json={'correo': correo, 'password': PASSWORD, 'clase': clase})


def archivo(nombre='ficticio.pdf'):
    return (nombre, PDF, 'application/pdf')


def ejecutar():
    for _ in range(60):
        try:
            hoy = date.fromisoformat(llamada('GET', '/fecha-operacion')['valor'])
            break
        except (httpx.HTTPError, RuntimeError):
            time.sleep(2)
    else:
        raise RuntimeError('El orquestador aislado no respondió.')
    correo_admin = 'arranque@example.test'
    if not llamada('GET', '/arranque')['hay_super_admin']:
        llamada('POST', '/cuentas/super-admin', json={'nombre': 'Arranque demostración', 'correo': correo_admin, 'password': PASSWORD})
    admin = login(correo_admin, 'personal')['token']
    existentes = {x['correo']: x for x in llamada('GET', '/cuentas', admin)}
    cuentas = [(puesto, None, f'{puesto}@example.test') for puesto in PUESTOS]
    cuentas += [('delegacion', nombre, f'delegacion{i:02d}@example.test') for i, nombre in enumerate(DELEGACIONES, 1)]
    tokens = {}
    for puesto, delegacion, correo in cuentas:
        if correo not in existentes:
            llamada('POST', '/cuentas', admin, json={'nombre': f'Demostración {puesto} {delegacion or ""}', 'correo': correo,
                                                     'password': PASSWORD, 'puesto': puesto, 'delegacion': delegacion})
        cuenta = login(correo, 'personal')
        if cuenta['puesto'] != puesto or cuenta['delegacion'] != delegacion or not cuenta['activo']:
            raise RuntimeError(f'La cuenta {correo} ya existe con datos distintos; no se modificó.')
        tokens[delegacion if puesto == 'delegacion' else puesto] = cuenta['token']
    solicitantes = []
    for i in range(1, 16):
        correo = f'solicitante{i:02d}@example.test'
        r = cliente.post('/cuentas/solicitante', json={'nombre': f'Solicitante ficticio {i:02d}', 'correo': correo, 'password': PASSWORD})
        if r.status_code not in (200, 409):
            raise RuntimeError(f'Alta {correo}: {r.status_code} {r.text}')
        solicitantes.append(login(correo, 'solicitante')['token'])
    convocatorias = {c['titulo']: c for c in llamada('GET', '/convocatorias', tokens['convocatorias'])}
    abiertas = []
    for i in range(15):
        programa = PROGRAMAS[i % 5]
        titulo = f'DEMO {i + 1:02d} {programa}'
        clase = i // 5
        if titulo not in convocatorias:
            inicio = hoy - timedelta(days=15) if clase == 0 else hoy + timedelta(days=5) if i % 2 == 0 else hoy - timedelta(days=30)
            fin = hoy + timedelta(days=30) if clase == 0 else hoy + timedelta(days=30) if i % 2 == 0 else hoy - timedelta(days=5)
            fila = llamada('POST', '/convocatorias', tokens['convocatorias'], json={'titulo': titulo, 'texto': 'Convocatoria ficticia de demostración.',
                           'vigencia_inicio': inicio.isoformat(), 'vigencia_fin': fin.isoformat(), 'programas': [programa], 'documentos': ['Documento ficticio requerido']})
        else:
            fila = convocatorias[titulo]
        ident = fila['id']
        if not fila['tiene_pdf']:
            fila = llamada('POST', f'/convocatorias/{ident}/pdf', tokens['convocatorias'], files={'pdf': archivo()})
        if not any(a['nombre'] == 'Material ficticio' for a in fila['anexos']):
            claves = [item['clave'] if isinstance(item, dict) else item for item in (fila.get('programas') or [])]
            programa_anexo = claves[0] if claves else programa
            fila = llamada('POST', f'/convocatorias/{ident}/anexos', tokens['convocatorias'], data={'nombre': 'Material ficticio', 'tipo': 'material', 'programa': programa_anexo}, files={'archivo': archivo()})
        if clase != 1 and fila['estado'] == 'borrador':
            fila = llamada('POST', f'/convocatorias/{ident}/publicar', tokens['convocatorias'])
        if i < 5:
            abiertas.append(fila)
    print(f'Cuentas: {len(cuentas) + 1} de personal y {len(solicitantes)} solicitantes. Convocatorias de demostración: 15.', flush=True)
    etapas = ['borrador', 'enviada', 'subsanacion', 'recibida', 'juridico', 'tecnico', 'aprobada', 'lista_espera', 'no_aprobada', 'formalizada', 'entrega', 'informe', 'cerrada', 'queja', 'tecnico']
    for indice, solicitante in enumerate(solicitantes):
        tipo = ('persona_fisica', 'persona_juridica', 'nucleo_agrario')[indice % 3]
        for turno in range(4):
            numero = indice * 3 + turno if turno < 3 else 45 + indice
            nombre = f'DEMO-PREDIO-{numero + 1:02d}'
            programa = PROGRAMAS[numero % 5]
            convocatoria = abiertas[numero % 5]
            delegacion = DELEGACIONES[numero % 9]
            etapa = etapas[numero % len(etapas)]
            try:
                existentes_propios = llamada('GET', '/solicitudes', solicitante)
                fila = next((x for x in existentes_propios if x['nombre_predio'] == nombre), None)
                if fila is None:
                    personas = ([{'papel': 'titular', 'nombre': 'Titular ficticio'}, {'papel': 'segunda', 'nombre': 'Beneficiario ficticio'}] if tipo == 'persona_fisica' else
                                [{'papel': 'denominacion', 'nombre': 'Sociedad ficticia'}, {'papel': 'apoderado', 'nombre': 'Apoderado ficticio'}, {'papel': 'segunda', 'nombre': 'Beneficiario ficticio'}] if tipo == 'persona_juridica' else
                                [{'papel': 'denominacion', 'nombre': 'Núcleo ficticio'}, {'papel': 'titular', 'nombre': 'Presidencia ficticia'}, {'papel': 'secretaria', 'nombre': 'Secretaría ficticia'}, {'papel': 'tesoreria', 'nombre': 'Tesorería ficticia'}, {'papel': 'segunda', 'nombre': 'Presidencia ficticia'}])
                    if tipo == 'persona_fisica' and turno == 3:
                        personas += [{'papel': papel, 'nombre': f'{papel} ficticio'} for papel in ('otorgante', 'representante', 'testigo_1', 'testigo_2')]
                    cuerpo = {'convocatoria_id': convocatoria['id'], 'programa': programa, 'tipo': tipo, 'municipio': 'Toluca', 'delegacion': delegacion,
                              'nombre_predio': nombre, 'personas': personas, 'grupo': 'ninguno', 'etiqueta': {'persona_fisica': 'propietario', 'persona_juridica': 'sociedad', 'nucleo_agrario': 'nucleo_agrario'}[tipo],
                              'declaratoria_sin_litigio': True, 'aviso_privacidad': True, 'autoriza_correo': True,
                              'refrendos': [{'anio': 2025, 'folio': f'DEMO-{numero + 1:02d}'}] if turno == 1 else []}
                    fila = llamada('POST', '/solicitudes', solicitante, json=cuerpo)
                ident = fila['id']; ruta = f'/solicitudes/{ident}'
                if fila['estado'] == 'borrador' and (etapa != 'borrador' or numero == 45):
                    roles = {'persona_fisica': 'titular', 'persona_juridica': 'apoderado', 'nucleo_agrario': 'titular'}
                    persona_id = next(p['id'] for p in fila['personas'] if p['papel'] == roles[tipo])
                    requeridos = [('identificacion', '', persona_id), ('curp', '', persona_id), ('tenencia', '', 0), ('pedido', 'Documento ficticio requerido', 0)]
                    if tipo == 'persona_juridica': requeridos.append(('acta_constitutiva', '', 0))
                    if tipo == 'nucleo_agrario': requeridos.extend([('acta_eleccion', '', 0), ('acta_predio', '', 0)])
                    if any(p['papel'] == 'otorgante' for p in fila['personas']): requeridos.append(('carta_poder', '', 0))
                    for clase, titulo, persona in requeridos:
                        if not any(d['clase'] == clase and (not titulo or d['nombre'] == titulo) and (not persona or d['persona_id'] == persona) for d in fila['archivos']):
                            fila = llamada('POST', ruta + '/archivos', solicitante, data={'clase': clase, 'nombre': titulo or clase, 'persona_id': str(persona)}, files={'archivo': archivo()})
                    if not fila['tiene_poligono']:
                        x = -99.66 + (numero % 9) * 0.001
                        fila = llamada('POST', ruta + '/poligono', solicitante, json={'vertices': [{'lng': x, 'lat': 19.29}, {'lng': x + .002, 'lat': 19.29}, {'lng': x, 'lat': 19.292}]})
                    if etapa != 'borrador':
                        fila = llamada('POST', ruta + '/enviar', solicitante)
                if fila['estado'] == 'enviada' and etapa not in {'borrador', 'enviada'}:
                    marcas = [{'archivo_id': 0, 'correcto': True, 'nota': ''}] + [{'archivo_id': d['id'], 'correcto': True, 'nota': ''} for d in fila['archivos']]
                    if etapa == 'subsanacion':
                        fila = llamada('POST', ruta + '/correccion', tokens[delegacion], json={'correccion': 'Corrección ficticia', 'fecha_limite': (hoy + timedelta(days=4)).isoformat(), 'documentos': marcas})
                    else:
                        fila = llamada('POST', ruta + '/comprobante', tokens[delegacion], json={'quien_recibio': 'Delegación ficticia', 'fecha_recepcion': hoy.isoformat(), 'lugar_visita': 'Predio ficticio', 'fecha_visita': (hoy + timedelta(days=2)).isoformat(), 'documentos': marcas})
                if fila['estado'] == 'recibida' and etapa not in {'recibida', 'subsanacion'}:
                    marcas = [{'archivo_id': 0, 'correcto': True, 'nota': ''}] + [{'archivo_id': d['id'], 'correcto': True, 'nota': ''} for d in fila['archivos']]
                    fila = llamada('POST', ruta + '/dictamen-juridico', tokens['unidad_juridica'], data={'procede': 'procedente', 'documentos': json.dumps(marcas)}, files={'archivo': archivo()})
                if fila['estado'] == 'dictaminada_juridico' and etapa != 'juridico':
                    fila = llamada('POST', ruta + '/dictamen-tecnico', tokens['area_tecnica'], data={'marca': 'factible'}, files={'archivo': archivo()})
                if fila['estado'] == 'dictaminada_tecnico' and etapa not in {'juridico', 'tecnico'}:
                    resultado = etapa if etapa in {'lista_espera', 'no_aprobada'} else 'aprobada'
                    llamada('POST', f'/comite/solicitudes/{ident}/resolucion', tokens['comite'], data={'resultado': resultado, 'numero_sesion': 'DEMO', 'acuerdo': nombre, 'fecha_resolucion': hoy.isoformat(), 'motivo': 'Evidencia ficticia'}, files={'archivo': archivo()})
                    fila = llamada('GET', ruta, solicitante)
                if fila['estado'] == 'resuelta' and etapa in {'formalizada', 'entrega', 'informe', 'cerrada', 'queja'}:
                    archivos = [('archivo', archivo('contrato.pdf')), ('metas', archivo('metas.pdf')),
                                ('cuenta', archivo('cuenta.pdf')), ('anexo', archivo('anexo.pdf'))]
                    fila = llamada('POST', f'/finanzas/solicitudes/{ident}/contrato', tokens['administracion_finanzas'],
                                   data={'formalizado': 'si', 'compromisos': 'Compromiso ficticio', 'clabe': '012345678901234567'}, files=archivos)
                if fila['estado'] == 'formalizada' and etapa in {'entrega', 'informe', 'cerrada', 'queja'} and not fila['entregas']:
                    rol = 'fiduciaria' if programa == 'PSA' else 'administracion_finanzas'
                    prefijo = 'fiduciaria' if programa == 'PSA' else 'finanzas'
                    fila = llamada('POST', f'/{prefijo}/entregas/{ident}', tokens[rol], data={'fecha': hoy.isoformat(), 'tipo': 'Entrega ficticia', 'monto': '1000'}, files={'archivo': archivo('entrega.pdf')})
                if fila['estado'] == 'formalizada' and etapa in {'informe', 'cerrada', 'queja'}:
                    for entrega in fila['entregas']:
                        if not entrega['confirmada']:
                            fila = llamada('POST', f"/entregas/{entrega['id']}/confirmar", solicitante)
                if fila['estado'] == 'formalizada' and etapa in {'entrega', 'informe', 'cerrada', 'queja'} and fila['verificacion']:
                    pieza = fila['verificacion'][0]
                    if not pieza['documento_id']:
                        fila = llamada('POST', f'/seguimiento/solicitudes/{ident}/verificacion', tokens['seguimiento'], data={'clave': pieza['clave']}, files={'archivo': archivo('verificacion.pdf')})
                    if numero == 10 and fila['contrato']['compromisos']:
                        compromiso = fila['contrato']['compromisos'][0]['id']
                        try:
                            llamada('POST', f'/seguimiento/compromisos/{compromiso}', tokens['seguimiento'], data={'marcado': 'si'}, files={'archivo': archivo('minuta.pdf')})
                        except Exception as exc:
                            FALLOS.append({'expediente': nombre, 'etapa': 'HU-19 evidencia de compromiso', 'error': str(exc)})
                if fila['estado'] == 'formalizada' and etapa in {'informe', 'cerrada', 'queja'}:
                    claves = {'CC': ['fo_pb_509_a'], 'PSA': ['facturas', 'listas_raya', 'fotografias'], 'RHF': ['informe'], 'PS': ['informe'], 'MFS': ['informe']}[programa]
                    existentes_informe = {p['clave'] for p in fila['informe']['archivos'] if p['documento_id']}
                    for clave in claves:
                        if clave not in existentes_informe:
                            fila = llamada('POST', ruta + '/informe', solicitante, data={'clave': clave}, files={'archivo': archivo('informe.pdf')})
                    if etapa in {'cerrada', 'queja'} and fila['informe']['marca'] != 'aprobado':
                        fila = llamada('POST', f'/seguimiento/solicitudes/{ident}/informe', tokens['seguimiento'], data={'marca': 'aprobado'})
                    if etapa in {'cerrada', 'queja'} and not fila['cierre']['tipo']:
                        fila = llamada('POST', f'/seguimiento/solicitudes/{ident}/cierre', tokens['seguimiento'], data={'tipo': 'cierre'})
                if etapa == 'queja':
                    quejas = llamada('GET', '/quejas', solicitante)
                    if not any(q['solicitud_id'] == ident for q in quejas):
                        llamada('POST', '/quejas', solicitante, data={'solicitud_id': str(ident), 'texto': 'Queja ficticia de prueba'})
            except Exception as exc:
                FALLOS.append({'expediente': nombre, 'etapa': etapa, 'error': str(exc)})
                print(f'BLOQUEADO {nombre}: {exc}', flush=True)
    conteos = {}
    for convocatoria in abiertas:
        actual = llamada('GET', f"/convocatorias/{convocatoria['id']}", tokens['convocatorias'])
        if not actual.get('resultado'):
            try:
                llamada('POST', f"/comite/convocatorias/{convocatoria['id']}/publicar", tokens['comite'])
            except Exception as exc:
                FALLOS.append({'convocatoria': convocatoria['titulo'], 'etapa': 'publicación de resultados', 'error': str(exc)})
    for solicitante in solicitantes:
        for fila in llamada('GET', '/solicitudes', solicitante):
            if fila['nombre_predio'].startswith('DEMO-PREDIO-'):
                conteos[fila['estado']] = conteos.get(fila['estado'], 0) + 1
    reporte = {'solicitudes_por_estado': conteos, 'bloqueos': FALLOS}
    if os.getenv('FEPI_DEMO_REPORTES') == '/reportes':
        with open('/reportes/ultimo-seed.json', 'w', encoding='utf-8') as salida:
            json.dump(reporte, salida, ensure_ascii=False, indent=2)
    print(json.dumps(reporte, ensure_ascii=False, indent=2))
    if FALLOS:
        raise SystemExit(1)


def limpiar_borradores():
    if '--confirmar' not in sys.argv:
        sys.exit('Para borrar los borradores de demostración: sh infra/demo.sh limpiar-borradores --confirmar')
    token = login('convocatorias@example.test', 'personal')['token']
    esperados = {f'DEMO {i + 1:02d} {PROGRAMAS[i % 5]}' for i in range(5, 10)}
    borrados = []
    for fila in llamada('GET', '/convocatorias', token):
        if fila['titulo'] in esperados and fila['estado'] == 'borrador':
            llamada('DELETE', f"/convocatorias/{fila['id']}", token)
            borrados.append(fila['titulo'])
    print(json.dumps({'borradores_eliminados': borrados}, ensure_ascii=False))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'limpiar-borradores':
        limpiar_borradores()
    elif len(sys.argv) == 1:
        ejecutar()
    else:
        sys.exit('Acción desconocida')
