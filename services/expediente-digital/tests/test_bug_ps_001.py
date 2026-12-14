import pytest

from app.geometria import a_wkt
from app.modelos import Solicitud
from app.solicitudes import requisitos_visita_completos
from test_validacion_superficie import entorno, cabeceras

RUTA = '/interno/v1/solicitudes/1'
VERTICES = {'vertices': [{'lat': 19, 'lng': -99}, {'lat': 19, 'lng': -99.01}, {'lat': 19.01, 'lng': -99}]}


@pytest.mark.parametrize('programa', ['CC', 'PSA', 'RHF', 'PS'])
@pytest.mark.parametrize(('campo', 'pdf'), [(False, False), (True, False), (False, True), (True, True)])
def test_requisitos_avance(entorno, monkeypatch, programa, campo, pdf):
    monkeypatch.setattr('app.solicitudes._aplicar_predio', lambda db, fila, puntos: setattr(fila, 'wkt', a_wkt(puntos)))
    client, Session = entorno
    with Session() as db:
        db.get(Solicitud, 1).programa = programa
        db.commit()
    if campo:
        assert client.post(RUTA + '/informe-visita/poligono', headers=cabeceras(), json=VERTICES).status_code == 200
    if pdf:
        assert client.post(RUTA + '/validacion-superficie/evidencia', headers=cabeceras(), files={'archivo': ('visita.pdf', b'%PDF-1.4 prueba', 'application/pdf')}).status_code == 200
    with Session() as db:
        assert requisitos_visita_completos(db.get(Solicitud, 1)) == (campo and pdf)
    borrador = client.put(RUTA + '/informe-visita', headers=cabeceras(), json={'version': 0, 'estado': 'borrador', 'datos': {}})
    assert borrador.status_code == (200 if campo and pdf else 409), borrador.text
    with Session() as db:
        assert (db.get(Solicitud, 1).informe_visita is not None) == (campo and pdf)
    respuesta = client.post(RUTA + '/dictamen-juridico', headers=cabeceras('unidad_juridica'), data={'procede': 'incorrecto'})
    assert respuesta.status_code == (422 if campo and pdf else 409)


def test_mfs_exento_y_pdf_invalido(entorno):
    client, Session = entorno
    r = client.post(RUTA + '/validacion-superficie/evidencia', headers=cabeceras(), files={'archivo': ('visita.pdf', b'no es pdf', 'application/pdf')})
    assert r.status_code == 422
    with Session() as db:
        fila = db.get(Solicitud, 1)
        fila.programa = 'MFS'
        assert requisitos_visita_completos(fila)
        db.commit()
    r = client.put(RUTA + '/informe-visita', headers=cabeceras(), json={'version': 0, 'estado': 'borrador', 'datos': {}})
    assert r.status_code == 200, r.text
