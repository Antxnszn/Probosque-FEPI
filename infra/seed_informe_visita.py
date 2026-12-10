"""Casos independientes de tarea 15 mediante las API del entorno aislado."""
import json

from seed_demo import archivo, llamada, login

PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')


def ejecutar():
    solicitante = login('solicitante01@example.test', 'solicitante')['token']
    delegacion = login('delegacion02@example.test', 'personal')['token']
    convocatorias = login('convocatorias@example.test', 'personal')['token']
    disponibles = llamada('GET', '/convocatorias', convocatorias)
    propias = llamada('GET', '/solicitudes', solicitante)
    fecha = llamada('GET', '/fecha-operacion')['valor']
    for indice, programa in enumerate((*PROGRAMAS, 'CC')):
        nombre = f'DEMO T15 {programa}' + (' PENDIENTE' if indice == 5 else '')
        existente = next((s for s in propias if s['nombre_predio'] == nombre), None)
        if existente:
            print(json.dumps({'programa': programa, 'id': existente['id'], 'estado': existente['estado'], 'preexistente': True}), flush=True)
            continue
        convocatoria = next(c for c in disponibles if c.get('estado') == 'publicada' and c.get('lectura') == 'Recepción abierta' and any(p['clave'] == programa for p in c.get('programas', [])))
        datos = {'carta_poder_activa': 'no'}
        if programa in ('CC', 'RHF', 'PS'):
            datos['superficie_total'] = '5'
        if programa == 'PSA':
            datos['superficie_estatal'] = '5'
        if programa == 'RHF':
            datos['preservacion_2023'] = '5'
        if programa == 'PS':
            datos['mantenimiento_2023'] = '5'
        solicitud = {'convocatoria_id': convocatoria['id'], 'programa': programa, 'tipo': 'persona_fisica',
                     'municipio': 'Naucalpan de Juárez', 'delegacion': 'Naucalpan', 'nombre_predio': nombre,
                     'etiqueta': 'propietario', 'grupo': 'ninguno', 'datos_tecnicos': datos,
                     'declaratoria_sin_litigio': True, 'aviso_privacidad': True,
                     'personas': [{'papel': 'titular', 'nombre': f'Titular ficticio {programa}'}, {'papel': 'segunda', 'nombre': f'Beneficiario ficticio {programa}'}]}
        fila = llamada('POST', '/solicitudes', solicitante, json=solicitud)
        ruta = f"/solicitudes/{fila['id']}"
        requisitos = llamada('POST', '/solicitudes/requisitos-documentales', solicitante, json={'solicitud_id': fila['id'], 'solicitud': fila})
        for requisito in requisitos:
            if not requisito['obligatorio'] or requisito['cargado']:
                continue
            clave = requisito['clave']
            clase = clave.split(':')[0]
            titulo = requisito['nombre'] if clase == 'pedido' else clase
            fila = llamada('POST', ruta + '/archivos', solicitante, data={'clase': clase, 'nombre': titulo, 'persona_id': str(requisito.get('persona_id') or 0)}, files={'archivo': archivo()})
        x = -99.25 + indice * .002
        llamada('POST', ruta + '/poligono', solicitante, json={'vertices': [{'lng': x, 'lat': 19.45}, {'lng': x + .001, 'lat': 19.45}, {'lng': x, 'lat': 19.451}]})
        fila = llamada('POST', ruta + '/enviar', solicitante)
        marcas = [{'archivo_id': 0, 'correcto': True}] + [{'archivo_id': d['id'], 'correcto': True} for d in fila['archivos'] if d['clase'] != 'acuse']
        fila = llamada('POST', ruta + '/comprobante', delegacion, json={'quien_recibio': 'Delegación de prueba', 'fecha_recepcion': fecha, 'lugar_visita': 'Lugar ficticio', 'fecha_visita': fecha, 'documentos': marcas})
        estado = 'pendiente' if indice in (0, 5) else 'borrador' if indice in (1, 3) else 'finalizado'
        if estado != 'pendiente':
            informe = {'version': 0, 'estado': estado, 'tecnico': 'Personal técnico ficticio', 'observaciones': 'Registro de demostración', 'datos': {}, 'documentos': []}
            if programa != 'MFS':
                informe['fecha_visita'] = '2020-01-01'
            llamada('PUT', ruta + '/informe-visita', delegacion, json=informe)
        print(json.dumps({'programa': programa, 'id': fila['id'], 'informe': estado}), flush=True)


if __name__ == '__main__':
    ejecutar()
