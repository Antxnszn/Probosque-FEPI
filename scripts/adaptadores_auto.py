"""Adaptadores locales para lotes AUTO. No modifica módulos históricos.
Instalar junto a usuarios_auto.py y flujo_automatico.py en scripts/.
"""
from __future__ import annotations
import hashlib
import json
import re
import subprocess
import traceback
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from types import FunctionType, SimpleNamespace
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader, PdfWriter
from cc_automation.comun.modelos import BASE, ROOT
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.registro_solicitante import api_get, login as login_solicitante
from cc_automation.comun.flujo import FlujoSolicitud, pdf_ficticio
from cc_automation.areas import convocatorias as conv, solicitud as sol, delegacion as deleg
from cc_automation.automatico import evaluacion as ev, reanudar as rean, indicadores
from usuarios_auto import PROGRAMAS, PERFILES, PATRON

API = '/api/tramite/v1'

class Bloqueo(RuntimeError):
    pass


def resultado(estado, detalle, **extra):
    return dict(estado=estado, detalle=detalle, **extra)


def guardar(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


def local():
    u = urlparse(BASE)
    if u.scheme != 'http' or u.hostname not in ('localhost','127.0.0.1','::1') or u.username or u.password:
        raise Bloqueo('Solo se permite el entorno local.')
    return u.scheme, u.netloc


def validar_caso(c):
    m = PATRON.fullmatch(c['correo'])
    p, t = c['programa'], c['tipo']
    if p not in PROGRAMAS or t not in PERFILES or not m or m[1].upper()!=p or m[2]!=t.replace('_',''):
        raise Bloqueo('Cuenta AUTO inválida.')
    esperado = f'AUTO-{p}-{m[3]}-{PERFILES.index(t)+1:02d}'
    if c['escenario']!=esperado or c['nombre_predio']!=f'PREDIO FICTICIO {esperado}':
        raise Bloqueo('Escenario AUTO incompatible con el titular.')


def sql(db, query):
    # Solo consultas SELECT construidas con datos validados y literales controlados.
    if db not in ('fepi_orquestador','fepi_expediente_digital') or not query.lstrip().upper().startswith('SELECT ') or ';' in query:
        raise Bloqueo('Consulta de lectura no autorizada.')
    compose = Path(ROOT).parent/'infra'/'docker-compose.yml'
    proc = subprocess.run(['docker','compose','-f',str(compose),'exec','-T','-e','PGOPTIONS=-c default_transaction_read_only=on','db','psql','-X','-At','-v','ON_ERROR_STOP=1','-U','probosque','-d',db,'-c',query],capture_output=True,text=True,timeout=25)
    if proc.returncode:
        raise Bloqueo(f'Consulta local de lectura fallida: {db}.')
    try: return json.loads(proc.stdout)
    except ValueError: raise Bloqueo('Resultado SQL no verificable.') from None


def cuenta_id(c):
    validar_caso(c)
    q = f"SELECT COALESCE(json_agg(id),'[]'::json) FROM cuenta WHERE lower(btrim(correo))='{c['correo']}' AND clase='solicitante' AND activo IS TRUE"
    ids = sql('fepi_orquestador',q)
    if len(ids)!=1 or type(ids[0]) is not int or ids[0]<=0:
        raise Bloqueo('Cuenta AUTO activa no identificada de forma única.')
    return ids[0]


def registro_local(c):
    validar_caso(c)
    owner=cuenta_id(c)
    q = ("SELECT COALESCE(json_agg(row_to_json(t)),'[]'::json) FROM "
         "(SELECT id,cuenta_id,programa,convocatoria_id,nombre_predio,estado,folio,prefolio,delegacion,dictamen_juridico,dictamen_tecnico "
         f"FROM solicitud WHERE upper(btrim(nombre_predio))='{c['nombre_predio']}' OR cuenta_id={owner}) t")
    filas=sql('fepi_expediente_digital',q)
    if not filas: return None
    if len(filas)!=1:
        raise Bloqueo('El titular o escenario AUTO tiene múltiples expedientes; no se elegirá ninguno.')
    f=filas[0]
    if f['cuenta_id']!=owner or f['programa']!=c['programa'] or f['nombre_predio']!=c['nombre_predio'] or (c.get('convocatoria_id') is not None and f['convocatoria_id']!=c['convocatoria_id']) or (c.get('solicitud_id') is not None and f['id']!=c['solicitud_id']):
        raise Bloqueo('El expediente existente no coincide con el lote, titular y convocatoria.')
    return f


def identidad(f,c,ident=None,convocatoria=None):
    if (f.get('programa')!=c['programa'] or f.get('nombre_predio')!=c['nombre_predio'] or
        f.get('id')!=(ident if ident is not None else c.get('solicitud_id')) or
        f.get('convocatoria_id')!=(convocatoria if convocatoria is not None else c.get('convocatoria_id'))):
        raise Bloqueo('Identidad API no coincide con el expediente AUTO.')
    if 'cuenta_id' in f and f['cuenta_id']!=cuenta_id(c):
        raise Bloqueo('Titular API diferente del autorizado.')
    return f


def clonar(fn, **overrides):
    """Contexto privado de función: no cambia globals de módulos originales."""
    g=dict(fn.__globals__); g.update(overrides)
    f=FunctionType(fn.__code__,g,fn.__name__,fn.__defaults__,fn.__closure__)
    f.__kwdefaults__=fn.__kwdefaults__
    return f


class Guardia:
    """Permite solo login, lectura y rutas explícitas de una operación local."""
    def __init__(self):
        self.origen=local(); self.armada=False; self.crear=None; self.id=None
        self.base_creacion=None; self.validar_creada=None; self.sufijos=set(); self.permitidas=set(); self.consultas=set(); self.vistas=set(); self.http=[]

    def ruta(self,r):
        req=r.request; u=urlparse(req.url); metodo=req.method; path=u.path
        if (u.scheme,u.netloc)!=self.origen: return r.abort()
        if metodo in ('GET','HEAD','OPTIONS') or (metodo,path)==('POST',API+'/sesion') or (metodo,path) in self.consultas:
            return r.continue_()
        if not self.armada: return r.abort()
        if self.crear is not None and path==self.base_creacion and metodo=='POST' and self.id is None:
            if ('CREATE',path) in self.vistas: return r.abort()
            try: ok=self.crear(req.post_data_json)
            except Exception: ok=False
            if not ok: return r.abort()
            self.vistas.add(('CREATE',path))
            try:
                resp=r.fetch(max_redirects=0,timeout=20000)
                if resp.ok:
                    f=resp.json(); ident=f.get('id')
                    if type(ident) is int and ident>0 and self.validar_creada and self.validar_creada(f):
                        self.id=ident
                return r.fulfill(response=resp)
            except Exception:
                return r.abort()
        permitido=(metodo,path) in self.permitidas
        if self.id and self.base_creacion:
            permitido=permitido or any(metodo==m and path==f'{self.base_creacion}/{self.id}{s}' for m,s in self.sufijos)
        if not permitido: return r.abort()
        clave=(metodo,path)
        if path.endswith('/archivos'):
            # Distintas clases/personas pueden requerir varios POST de documentos.
            # Se compara el payload sin guardar su contenido en el reporte.
            clave+=(hashlib.sha256(req.post_data_buffer or b'').hexdigest(),)
        if clave in self.vistas: return r.abort()
        self.vistas.add(clave)
        return r.continue_()

    def observar(self,r):
        if r.status>=400 or (r.request.method not in ('GET','HEAD','OPTIONS') and urlparse(r.url).path!=API+'/sesion'):
            self.http.append(dict(metodo=r.request.method,ruta=urlparse(r.url).path,estado=r.status))


@contextmanager
def navegador(guardia, carpeta):
    carpeta.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        try:
            page=browser.new_page(viewport={'width':1440,'height':1100},service_workers='block')
            page.set_default_timeout(15000); page.route('**/*',guardia.ruta); page.on('response',guardia.observar)
            try: yield page
            except BaseException:
                try: page.screenshot(path=str(carpeta/'error.png'),full_page=True)
                except Exception: pass
                raise
        finally:
            browser.close()


def cuenta_personal(page,puesto):
    rean.login(page,puesto)


def pdfs_convocatoria(p,carpeta):
    cfg=conv.PROGRAMAS[p]
    originales=[Path(cfg[k]) for k in ('convocatoria','reglas')]
    rutas=[]
    for original in originales:
        if original.is_file():
            conv.pdf_path(original); rutas.append(original); continue
        if not Path(conv.GAZETTE).is_file():
            raise Bloqueo('Falta Gaceta2026.pdf local; no se descargará ni se inventarán documentos.')
        lector=conv.validate_gazette(conv.GAZETTE)
        a,b=conv.PDF_RANGES[original.resolve()]
        w=PdfWriter()
        for i in range(a-1,b): w.add_page(lector.pages[i])
        dst=carpeta/original.name
        with dst.open('wb') as f: w.write(f)
        if len(PdfReader(dst).pages)!=b-a+1: raise Bloqueo('Extracción incompleta de Gaceta.')
        rutas.append(dst)
    return rutas


def convocatoria(programa, carpeta, autorizado, ident=None):
    g=Guardia(); cfg=conv.PROGRAMAS[programa]
    with navegador(g,carpeta) as page:
        conv.login(page,'convocatorias@example.test',CredencialesLocales.password())
        filas=api_get(page,'/convocatorias')
        propias=[f for f in filas if conv.is_programa(f,programa)]
        candidatas=[f for f in propias if conv.esta_lista(f,programa) and f.get('titulo')==cfg['titulo'] and (ident is None or f['id']==ident)]
        if len(candidatas)==1:
            return resultado('REUSED','Convocatoria local de prueba publicada, abierta y con PDF registrados.',convocatoria_id=candidatas[0]['id'])
        if propias or ident is not None or any(f.get('titulo')==cfg['titulo'] for f in filas):
            raise Bloqueo('Convocatoria existente no inequívoca, no abierta o no de prueba. No se editará ni duplicará.')
        if not autorizado: return resultado('NOT_TESTED','No se autorizó crear la convocatoria.')
        pdf,reglas=pdfs_convocatoria(programa,carpeta)
        hoy=date.fromisoformat(api_get(page,'/fecha-operacion')['valor'])
        page.goto(BASE+'/tramite/convocatorias/nueva'); form=page.locator('#form-convocatoria'); form.wait_for()
        for k,v in {'titulo':cfg['titulo'],'texto':cfg['texto'],'vigencia_inicio':hoy.isoformat(),'vigencia_fin':(hoy+timedelta(days=30)).isoformat()}.items(): form.locator(f'[name="{k}"]').fill(v)
        for box in form.locator('input[name="programa"][type="checkbox"]').all():
            if box.is_checked(): box.uncheck()
        form.get_by_label(cfg['nombre'],exact=True).check()
        expect(form.locator('input[name="programa"]:checked')).to_have_count(1)
        form.locator('input[name="pdf"]').set_input_files(str(pdf)); form.locator('input[name="reglas"]').set_input_files(str(reglas))
        if any(conv.is_programa(f,programa) or f.get('titulo')==cfg['titulo'] for f in api_get(page,'/convocatorias')):
            raise Bloqueo('Apareció otra convocatoria; no se creará.')
        g.base_creacion=API+'/convocatorias'; g.crear=lambda b:b.get('titulo')==cfg['titulo'] and b.get('programas')==[programa]
        g.validar_creada=lambda f:f.get('titulo')==cfg['titulo'] and conv.es_exclusiva(f,programa)
        g.sufijos={('POST','/pdf'),('POST','/reglas'),('POST','/publicar')}
        page.screenshot(path=str(carpeta/'antes.png'),full_page=True); g.armada=True
        try:
            with page.expect_response(lambda r:r.request.method=='POST' and urlparse(r.url).path==g.base_creacion,timeout=25000) as pending:
                form.get_by_role('button',name='Publicar',exact=True).click()
            if not pending.value.ok or not g.id: raise Bloqueo('No se confirmó la creación de convocatoria.')
            page.wait_for_url(lambda u:urlparse(u).path in ('/tramite',f'/tramite/convocatorias/{g.id}/editar'),timeout=30000)
        finally: g.armada=False; guardar(carpeta/'http.json',g.http)
        final=[f for f in api_get(page,'/convocatorias') if f['id']==g.id and f.get('titulo')==cfg['titulo'] and conv.esta_lista(f,programa)]
        if len(final)!=1: raise Bloqueo('Creación parcial: no se confirmó publicación y documentos. No repetir automáticamente.')
        return resultado('PASS','Convocatoria de prueba publicada por UI y verificada.',convocatoria_id=g.id)


class PaginaCaptura:
    """Los capturadores antiguos intentan instalar sus rutas manuales.
    La sesión AUTO ya tiene una guardia más restrictiva; no instala una segunda.
    """
    def __init__(self,page): self.page=page
    def __getattr__(self,k): return getattr(self.page,k)
    def route(self,pattern,handler):
        if pattern!='**/*': raise Bloqueo('Ruta de captura histórica desconocida.')
        # Guardia instalada en navegador(), con validación de cuerpo y ID.


class CapturaAuto(sol.FlujoMultiprograma):
    def __init__(self,c,g): self.c=c; self.g=g
    def ejecutar(self,page,config,carpeta,res):
        mapa=dict(sol.CUENTAS_POR_PROGRAMA)
        mapa[self.c['programa']]=(SimpleNamespace(correo=self.c['correo'],tipo=self.c['tipo']),)
        original=FlujoSolicitud.ejecutar if self.c['programa'] in ('CC','PSA') else sol.FlujoMultiprograma.ejecutar
        # Copia privada de la tabla de cuentas; no se modifica el catálogo base.
        fn=clonar(original,CUENTAS_POR_PROGRAMA=mapa)
        fn(self,PaginaCaptura(page),config,carpeta,res)
    def persistir_y_enviar(self,page,card,config,carpeta,res,convoc,predio,permiso):
        if registro_local(self.c) is not None: raise Bloqueo('Apareció un expediente antes del envío.')
        if any(x.get('estado') in ('FAIL','BLOCKED') for x in res['resultados']): raise Bloqueo('Captura inválida; no se enviará.')
        g=self.g; g.base_creacion=API+'/solicitudes'
        g.crear=lambda b:b.get('programa')==self.c['programa'] and b.get('convocatoria_id')==self.c['convocatoria_id'] and b.get('nombre_predio')==self.c['nombre_predio']
        g.validar_creada=lambda f:f.get('programa')==self.c['programa'] and f.get('convocatoria_id')==self.c['convocatoria_id'] and f.get('nombre_predio')==self.c['nombre_predio'] and f.get('cuenta_id')==cuenta_id(self.c)
        g.sufijos={('POST','/archivos'),('POST','/shapefile'),('POST','/poligono'),('POST','/enviar')}
        g.armada=True
        try:
            with page.expect_response(lambda r:r.request.method=='POST' and urlparse(r.url).path==g.base_creacion,timeout=25000) as pending:
                card.get_by_role('button',name='Enviar',exact=True).click()
            if not pending.value.ok or not g.id: raise Bloqueo('No se confirmó la creación de solicitud.')
            page.wait_for_url(lambda u:urlparse(u).path==f'/tramite/solicitudes/{g.id}',timeout=60000)
        finally: g.armada=False
        filas=api_get(page,'/solicitudes'); matches=[f for f in filas if f.get('id')==g.id]
        bd=registro_local(self.c)
        if len(matches)!=1 or not bd or bd['id']!=g.id: raise Bloqueo('No se confirmó expediente único por API y BD.')
        identidad(matches[0],self.c,g.id,self.c['convocatoria_id'])
        res.update(solicitud_id=g.id,estado_final=bd['estado'],prefolio=bd.get('prefolio'))
        if bd['estado']!='enviada' or not bd.get('prefolio'):
            raise Bloqueo('Solicitud parcial o borrador. Se conserva el ID; no se creará otra.')


def solicitud(c,carpeta,autorizado):
    validar_caso(c); previa=registro_local(c)
    if previa:
        if previa['estado']=='borrador' or not previa.get('prefolio'):
            return resultado('BLOCKED','Existe borrador o envío parcial. Recuperar manualmente; no se duplica.',solicitud_id=previa['id'])
        return resultado('REUSED','Envío anterior identificado por titular, escenario, convocatoria y prefolio.',solicitud_id=previa['id'])
    if not autorizado: return resultado('NOT_TESTED','Envío no autorizado.')
    g=Guardia(); g.consultas.add(('POST',API+'/solicitudes/requisitos-documentales'))
    res={'resultados':[],'capturas':[],'http_errores':[],'errores_playwright':[],'programa':c['programa'],'escenario':c['escenario']}
    config=dict(c, password=CredencialesLocales.password(),grupos=['7'],municipio='Toluca' if c['programa']=='CC' else sol.MUNICIPIOS[c['tipo']],folio='',accion='enviar',superficie_ha=sol.SUPERFICIES.get(c['programa'],2.0))
    try:
        with navegador(g,carpeta) as page:
            CapturaAuto(c,g).ejecutar(page,config,carpeta,res)
        return resultado('PASS','Solicitud enviada por UI; ID y prefolio verificados.',solicitud_id=res['solicitud_id'])
    finally:
        config.pop('password',None)
        # No almacenar trazas Playwright que pudieran contener credenciales.
        res.pop('errores_playwright',None); res['http']=g.http
        guardar(carpeta/'resultado_captura.json',res)


def leer_expediente(c,carpeta):
    bd=registro_local(c)
    if not bd or bd['id']!=c.get('solicitud_id'): raise Bloqueo('No existe el expediente AUTO seleccionado.')
    g=Guardia()
    with navegador(g,carpeta) as page:
        if bd['estado']=='borrador': login_solicitante(page,c['correo'],CredencialesLocales.password())
        else: cuenta_personal(page,'coordinacion_delegaciones')
        f=api_get(page,f"/solicitudes/{bd['id']}")
        identidad(f,c)
        return f


class DelegacionAuto(deleg.DelegacionAutomation):
    def __init__(self,g,c): super().__init__(); self.g=g; self.c=c

    def llenar(self,scope,etiqueta,valor):
        # React actualiza el textContent/defaultValue del textarea controlado.
        # get_by_label(exact=True) puede perder la coincidencia después de fill.
        self.resultado['paso_actual'] = f'Capturar y comprobar: {etiqueta}'
        if etiqueta != 'Observaciones técnicas':
            return super().llenar(scope,etiqueta,valor)
        entrada = scope.locator('label').filter(has_text=re.compile(r'^\s*Observaciones técnicas')).locator('textarea')
        expect(entrada).to_have_count(1, timeout=5000)
        expect(entrada).to_be_editable(timeout=5000)
        entrada.fill(str(valor))
        expect(entrada).to_have_value(str(valor),timeout=5000)

    def cargar_archivos_visita(self,page,form,municipio,area):
        self.resultado['paso_actual'] = 'Seleccionar shapefile y evidencia PDF; comprobar FileList y UI'
        return super().cargar_archivos_visita(page,form,municipio,area)

    def recepcion(self,page,fila,revision):
        self.resultado['paso_actual'] = 'Capturar recepción y marcas documentales'
        try:
            return super().recepcion(page,fila,revision)
        except RuntimeError as exc:
            if self.programa == 'MFS' and 'exige fecha de visita para MFS' in str(exc):
                self.resultado['origen_bloqueo'] = 'sistema: requisito de fecha de visita para MFS'
                raise Bloqueo('MFS: la recepción exige fecha de visita presencial aunque el flujo es de gabinete. No se envió el comprobante ni se inventó una fecha. Corregir regla en frontend/backend y reanudar.') from exc
            raise

    def confirmar_ui(self,page,boton,operaciones,verificar):
        self.resultado['paso_actual'] = f'Guardar una vez: {boton}'
        self.operaciones=list(operaciones)
        base=f'{API}/solicitudes/{self.ident}/'
        self.g.permitidas={(m,base+s) for m,s in operaciones}
        if registro_local(self.c)['id']!=self.ident: raise Bloqueo('Identidad cambió antes de guardar.')
        self.g.armada=True
        try:
            m,s=operaciones[-1]
            with page.expect_response(lambda r:r.request.method==m and urlparse(r.url).path==base+s,timeout=35000) as pending:
                page.get_by_role('button',name=boton,exact=True).click()
            if not pending.value.ok: raise Bloqueo(f'{boton}: HTTP {pending.value.status}.')
            page.wait_for_timeout(500)
        finally: self.g.armada=False
        self.resultado['paso_actual'] = 'Verificar persistencia posterior al guardado'
        verificar()
        self.captura(page,'despues')
    def activar_solo_lectura(self,page):
        self.g.armada=False; self.g.consultas.clear(); self.solo_lectura=True
    def esperar_usuario(self,page,mensaje,observar=None):
        # En modo AUTO nunca hay una segunda interacción. Consulta solamente.
        if observar: observar(forzar=True)


def delegacion(c,etapa,carpeta,autorizado):
    bd=registro_local(c); ident=c['solicitud_id']
    if not bd or bd['id']!=ident: raise Bloqueo('No existe expediente seleccionado.')
    if etapa in ('visita','informe','finalizar') and c['programa']=='MFS':
        return resultado('NO_APLICA','El módulo actual de MFS no realiza visita presencial; revisión de gabinete por Área Técnica.')
    if etapa=='recepcion' and bd.get('folio') and bd['estado'] not in ('enviada','borrador','subsanacion'):
        return resultado('REUSED','Folio y estado posterior a recepción comprobados en BD.')
    if bd['estado'] not in ('enviada','recibida'):
        # No intentar acceder con Delegación a un expediente que ya salió de su bandeja.
        g=Guardia()
        with navegador(g,carpeta) as page:
            cuenta_personal(page,'coordinacion_delegaciones')
            f=api_get(page,f'/solicitudes/{ident}'); identidad(f,c)
            inf=f.get('informe_visita') or {}
            asociados=set(inf.get('documentos') or [])
            # Verificar clase de evidencia en BD, no equiparar diagnóstico con evidencia.
            docs=sql('fepi_expediente_digital', f"SELECT COALESCE(json_agg(row_to_json(t)),'[]'::json) FROM (SELECT id,clase FROM documento_solicitud WHERE solicitud_id={int(ident)} AND clase IN ('evidencia_visita','minuta_visita')) t")
            audit=deleg.auditar_archivos_visita(f,{'informe':inf,'documentos':docs})
            guardar(carpeta/'visita_historica.json',audit)
            completa=(audit['poligono_persistido'] and audit['evidencia_etapa4_asociada'] and audit['minutas'] and inf.get('version') and inf.get('fecha_visita') and inf.get('tecnico') and (deleg.numero((f.get('validacion_superficie') or {}).get('comprobada')) or 0)>0)
            if etapa in ('visita','informe') and completa:
                return resultado('REUSED','Polígono, evidencia asociada, minuta, superficie e informe persistidos; sin reabrir.')
            if etapa=='finalizar' and completa and inf.get('estado')=='finalizado':
                return resultado('REUSED','Informe finalizado existente y evidencia verificada.')
        return resultado('BLOCKED','Expediente fuera de bandeja regional sin persistencia completa verificable; no se reabre ni sobrescribe.')
    if etapa in ('recepcion','visita','finalizar') and not autorizado:
        return resultado('NOT_TESTED','Escritura no autorizada.')
    correo={'toluca':'delegacion01@example.test','naucalpan':'delegacion02@example.test'}.get(str(bd['delegacion']).casefold())
    if not correo: raise Bloqueo('Delegación sin cuenta de pruebas configurada.')
    g=Guardia(); g.consultas.add(('POST',f'{API}/solicitudes/{ident}/validacion-superficie/calcular'))
    a=DelegacionAuto(g,c); a.programa=c['programa']; a.convocatoria_id=c['convocatoria_id']; a.ident=ident; a.carpeta=carpeta
    a.resultado.update(programa=a.programa,solicitud_id=ident,convocatoria_id=a.convocatoria_id,etapa=etapa)
    try:
        with navegador(g,carpeta) as page:
            a.resultado['paso_actual']='Autenticar y verificar cuenta regional'
            a.seguridad(page); cuenta=a.login(page,correo)
            if cuenta.get('delegacion')!=bd['delegacion']: raise Bloqueo('Cuenta regional incorrecta.')
            a.token=page.evaluate("localStorage.getItem('fepi_tramite_token')")
            a.resultado['paso_actual']='Consultar identidad del expediente'
            fila=api_get(page,f'/solicitudes/{ident}'); identidad(fila,c)
            if etapa=='informe':
                a.informe(page,fila)
            elif etapa=='finalizar':
                # Etapa separada: etapa 5 sigue siendo consulta exclusiva.
                antes=api_get(page,f'/solicitudes/{ident}/informe-visita'); inf=antes.get('informe') or {}
                if inf.get('estado')=='finalizado': return resultado('REUSED','Informe finalizado comprobado por API.')
                a.verificar_visita(nueva=False)
                if not a.resultado['persistencia_verificada'] or inf.get('estado')!='borrador': raise Bloqueo('Visita incompleta; no se finaliza.')
                page.goto(f'{BASE}/tramite/solicitudes/{ident}/informe-visita')
                page.get_by_role('heading',name='Identificación',exact=True).wait_for()
                path=f'{API}/solicitudes/{ident}/informe-visita'; g.permitidas={('PUT',path)}; g.armada=True
                try:
                    with page.expect_response(lambda r:r.request.method=='PUT' and urlparse(r.url).path==path,timeout=30000) as pending:
                        page.get_by_role('button',name='Finalizar informe',exact=True).click()
                    if not pending.value.ok: raise Bloqueo(f'Finalización HTTP {pending.value.status}.')
                finally: g.armada=False
                fin=(api_get(page,f'/solicitudes/{ident}/informe-visita').get('informe') or {})
                ok=fin.get('estado')=='finalizado' and int(fin.get('version') or 0)>int(inf.get('version') or 0) and set(inf.get('documentos') or [])<=set(fin.get('documentos') or [])
                return resultado('PASS' if ok else 'FAIL','Finalización y nueva versión comprobadas.' if ok else 'Finalización no persistida o pérdida de documentos.')
            else:
                a.resultado['paso_actual']='Abrir expediente y esperar formulario regional'
                page.goto(f'{BASE}/tramite/solicitudes/{ident}'); page.locator('.review-grid').first.wait_for()
                if etapa=='recepcion': a.recepcion(page,fila,'simulada')
                else: a.visita(page,fila)
            if a.resultado.get('persistencia_verificada'):
                reused=any(x.get('estado')=='REUSED' for x in a.resultado['resultados'])
                return resultado('REUSED' if reused else 'PASS','Persistencia y controles de Delegación comprobados por API.')
            return resultado('FAIL' if any(x.get('estado')=='FAIL' for x in a.resultado['resultados']) else 'BLOCKED','No se confirmó la etapa; revisar evidencia de Delegación.')
    except Exception as exc:
        # No guardar mensajes completos de Playwright: pueden incluir entradas de login.
        # Los marcos de código, fase, campo y rutas HTTP permiten localizar el fallo.
        marcos = traceback.extract_tb(exc.__traceback__)
        a.resultado['excepcion'] = {
            'tipo': type(exc).__name__,
            'paso': a.resultado.get('paso_actual','Delegación'),
            'marcos': [{'archivo':Path(m.filename).name,'funcion':m.name,'linea':m.lineno} for m in marcos[-12:]],
            'escrituras_autorizadas': [{'metodo':k[0],'ruta':k[1]} for k in sorted(g.vistas) if k[0] != 'CREATE'],
        }
        if isinstance(exc,Bloqueo):
            a.resultado['excepcion']['detalle']=str(exc)
            raise
        raise Bloqueo(f'{type(exc).__name__} durante {a.resultado["excepcion"]["paso"]}; revisar delegacion.json y persistencia antes de repetir.') from exc
    finally:
        a.resultado['http']=g.http; guardar(carpeta/'delegacion.json',a.resultado)


def evaluacion(c,etapa,carpeta,autorizado):
    fila=leer_expediente(c,carpeta/'consulta')
    if ev.verificado(fila,etapa): return resultado('REUSED','Resultado favorable previo verificado por API de Coordinación y titularidad en BD.')
    if not autorizado: return resultado('NOT_TESTED','Dictaminación no autorizada.')
    def ident(f,p,i,v):
        if p!=c['programa']: raise ev.Bloqueo('Programa distinto.')
        try: identidad(f,c,i,v)
        except Bloqueo as exc: raise ev.Bloqueo(str(exc)) from None
    def titular(f,p):
        bd=registro_local(c)
        if not bd or bd['id']!=c['solicitud_id'] or f.get('cuenta_id')!=bd['cuenta_id']: raise ev.Bloqueo('Titular AUTO no verificado.')
    fn=clonar(ev.ejecutar,identidad=ident,verificar_cuenta=titular)
    return fn(c['programa'],etapa,c['solicitud_id'],c['convocatoria_id'],carpeta,True)


def etapa_final(c,etapa,carpeta,autorizado):
    def ident(f,p,i,v):
        if p!=c['programa']: raise rean.Bloqueo('Programa distinto.')
        try: identidad(f,c,i,v)
        except Bloqueo as exc: raise rean.Bloqueo(str(exc)) from None
    def titular(f,p):
        bd=registro_local(c)
        if not bd or bd['id']!=c['solicitud_id'] or f.get('cuenta_id')!=bd['cuenta_id']: raise rean.Bloqueo('Titular AUTO no verificado.')
    def original(p,i,v):
        bd=registro_local(c)
        if not bd or bd['id']!=i or bd['programa']!=p or bd['convocatoria_id']!=v: raise rean.Bloqueo('Expediente AUTO no coincide.')
        return bd
    fn=clonar(rean.ejecutar,identidad=ident,verificar_cuenta=titular,original_local=original)
    return fn(c['programa'],etapa,c['solicitud_id'],c['convocatoria_id'],carpeta,autorizado)
