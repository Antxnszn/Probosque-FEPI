"""Punto de entrada independiente de pruebas AUTO, estrictamente secuencial.
No modifica flujo_integral.py ni los módulos existentes. Solo instancia local.
"""
from __future__ import annotations
import argparse
import csv
import fcntl
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from time import monotonic

from usuarios_auto import PROGRAMAS, LOTES, casos, siguiente_lote, verificar_manifest, guardar, BrowserLocal

ETAPAS=('Usuarios','Convocatorias','Solicitante','Delegación: recepción','Delegación: visita','Delegación: informe (consulta)','Finalización de informe','Unidad Jurídica','Área Técnica','Comité','Publicación de listas','Adhesión','Aviso de entrega','Formalización','Informe final del beneficiario','Seguimiento','Cierre','Gestión Documental','UIPPE: expedientes','Órgano de Control')
OK={'PASS','REUSED','NO_APLICA'}
ESTADOS=OK|{'FAIL','BLOCKED','NOT_TESTED'}


class Runner:
    def __init__(self,manifest,path,autorizado,escenario=None):
        from cc_automation.areas import usuarios
        import adaptadores_auto as ad
        self.ad=ad; self.usuarios=usuarios; ad.local()
        self.manifest=manifest; self.path=path; self.autorizado=autorizado
        self.escenario=escenario
        self.programas=[p for p in manifest['programas'] if not escenario or any(c['escenario']==escenario and c['programa']==p for c in manifest['casos'])]
        if not self.programas: raise ad.Bloqueo('Escenario fuera del lote.')
        self.folder=path.parent/'ejecuciones'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.folder.mkdir(parents=True,exist_ok=False); self.rows=[]; self.started=monotonic()
        self.contextos={}

    def persistir_manifest(self):
        if self.autorizado: guardar(self.path,self.manifest)

    def hacer(self,c,etapa,fn,carpeta):
        start=monotonic(); carpeta.mkdir(parents=True,exist_ok=True)
        try:
            r=fn()
            if not isinstance(r,dict) or r.get('estado') not in ESTADOS: raise self.ad.Bloqueo('Resultado del adaptador inválido.')
        except (Exception,SystemExit) as exc:
            # No exponer trazas de formularios de inicio de sesión ni tokens.
            detalle=str(exc) if isinstance(exc,self.ad.Bloqueo) else f'{type(exc).__name__}: no se confirmó la etapa; revisar evidencia y persistencia.'
            r={'estado':'BLOCKED','detalle':detalle}
        row=dict(programa=c['programa'],escenario=c.get('escenario',''),correo=c.get('correo',''),solicitud_id=c.get('solicitud_id'),convocatoria_id=c.get('convocatoria_id'),etapa=etapa,**{k:r[k] for k in ('estado','detalle')},duracion_segundos=round(monotonic()-start,3),evidencia=str(carpeta))
        for key in ('solicitud_id','convocatoria_id','http'):
            if key in r: row[key]=r[key]
        self.rows.append(row); self.ad.guardar(carpeta/'etapa.json',row)
        print(f'[{row["estado"]}] {c["programa"]} | {row["escenario"] or "programa"} | {etapa} | {row["detalle"]}',flush=True)
        self.report()
        return r

    def alta(self,c):
        u=self.usuarios; ad=self.ad; ad.validar_caso(c); clave=('solicitante',c['correo']); existentes=u.get_existing_users()
        if any(k[1].lower()==c['correo'] and k!=clave for k in existentes): raise ad.Bloqueo('Correo AUTO en conflicto.')
        if clave in existentes:
            if not u.cuenta_valida(existentes[clave]): raise ad.Bloqueo('Cuenta AUTO inactiva o incompatible.')
            ad.cuenta_id(c); return ad.resultado('REUSED','Cuenta AUTO activa y única verificada.')
        if not self.autorizado: return ad.resultado('NOT_TESTED','No se autorizó el alta.')
        from cc_automation.comun.credenciales import CredencialesLocales
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b=p.chromium.launch(headless=True)
            try: u.create_applicant(BrowserLocal(b,u.BASE_URL),f'{c["escenario"]} {c["tipo"]}',c['correo'],CredencialesLocales.password())
            finally: b.close()
        ad.cuenta_id(c); return ad.resultado('PASS','Cuenta AUTO creada por UI y verificada en BD.')

    def report(self):
        totals=Counter(x['estado'] for x in self.rows)
        data={'lote':self.manifest['lote'],'modo':'funcional' if self.autorizado else 'validacion','programas':self.programas,'escenario_seleccionado':self.escenario,'totales':dict(totals),'duracion_segundos':round(monotonic()-self.started,2),'resultados':self.rows}
        self.ad.guardar(self.folder/'resultado.json',data)
        cols=['programa','escenario','correo','solicitud_id','convocatoria_id','etapa','estado','detalle','duracion_segundos','evidencia','http']
        with (self.folder/'resultados.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore'); w.writeheader(); w.writerows(self.rows)
        lines=[f'# Lote AUTO-{data["lote"]}',f'Modo: {data["modo"]}',f'Alcance: {self.escenario or "lote completo"}','','| Programa | PASS | REUSED | FAIL | BLOCKED | NOT_TESTED | NO_APLICA |','|---|---:|---:|---:|---:|---:|---:|']
        for p in self.programas:
            counts=Counter(r['estado'] for r in self.rows if r['programa']==p)
            lines.append('| '+p+' | '+' | '.join(str(counts[s]) for s in ('PASS','REUSED','FAIL','BLOCKED','NOT_TESTED','NO_APLICA'))+' |')
        lines.extend(['',f'Total: {dict(totals)}',f'Duración: {data["duracion_segundos"]} s','','PASS = operación nueva o consulta ejecutada; REUSED = persistencia anterior comprobada. No equivale a una tasa de éxito E2E.'])
        (self.folder/'resumen.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')

    def caso(self,c,conv_result,folder):
        ad=self.ad
        def run(etapa,fn): return self.hacer(c,etapa,fn,folder/f'{ETAPAS.index(etapa)+1:02d}')
        def skip(etapa,motivo,estado='BLOCKED'): return run(etapa,lambda:ad.resultado(estado,motivo))
        alta=run('Usuarios',lambda:self.alta(c)); c['estado']=alta['estado']; c['detalle']=alta['detalle']; self.persistir_manifest()
        # Reuse per-program call; preserve existing bindings for resume.
        if conv_result['estado'] in OK:
            c['convocatoria_id']=conv_result['convocatoria_id']; self.persistir_manifest()
        run('Convocatorias',lambda:dict(conv_result))
        if alta['estado'] not in OK or conv_result['estado'] not in OK:
            for e in ETAPAS[2:]: skip(e,'Falta cuenta activa o convocatoria de prueba inequívoca.')
            return
        s=run('Solicitante',lambda:ad.solicitud(c,folder/'03',self.autorizado))
        # Recover an ID even on partial failure, without creating another application.
        try:
            bd=ad.registro_local(c)
            if bd:
                if c.get('solicitud_id') not in (None,bd['id']): raise ad.Bloqueo('ID del manifiesto cambió.')
                c['solicitud_id']=bd['id']; self.persistir_manifest()
        except Exception:
            bd=None
        if s['estado'] not in OK or not bd:
            for e in ETAPAS[3:]: skip(e,'Envío del expediente AUTO no confirmado.')
            return
        stop=None
        for e,key in [('Delegación: recepción','recepcion'),('Delegación: visita','visita'),('Delegación: informe (consulta)','informe'),('Finalización de informe','finalizar'),('Unidad Jurídica','juridica'),('Área Técnica','tecnica'),('Comité','comite')]:
            if stop:
                skip(e,f'Dependencia no confirmada: {stop}.')
                continue
            if key in ('recepcion','visita','informe','finalizar'):
                r=run(e,lambda k=key:ad.delegacion(c,k,folder/f'{ETAPAS.index(e)+1:02d}',self.autorizado))
            else:
                r=run(e,lambda k=key:ad.evaluacion(c,k,folder/f'{ETAPAS.index(e)+1:02d}',self.autorizado))
            if r['estado'] not in OK: stop=e
        # No publication: collective decisions and budget effects must be explicitly isolated.
        skip('Publicación de listas','Publicación colectiva no automatizada; requiere convocatoria aislada y acta válida.', 'NOT_TESTED' if not stop else 'BLOCKED')
        if stop:
            for e in ETAPAS[11:]: skip(e,f'Dependencia no confirmada: {stop}.')
            return
        adhesion=run('Adhesión',lambda:ad.etapa_final(c,'adhesion',folder/'12',self.autorizado))
        if adhesion['estado'] in OK:
            # No simular pagos si no hay publicación colectiva verificada.
            skip('Aviso de entrega','Requiere verificar previamente la lista publicada y el monto asignado; no se simulará entrega sin esa evidencia.','NOT_TESTED')
        else: skip('Aviso de entrega','Adhesión no confirmada.')
        def formal():
            f=ad.leer_expediente(c,folder/'14'); h=ad.rean.hechos(f)
            if h['formalizado']: return ad.resultado('REUSED','Contrato formalizado verificado en API.')
            if h['adhesion_ids'] and f.get('estado')=='resuelta': return ad.resultado('BLOCKED','Patrón BUG-GEN-001: adhesión persistida, sin formalización; no se forzará el estado.')
            return ad.resultado('BLOCKED','Formalización no confirmada; no se invoca el flujo antiguo.')
        f=run('Formalización',formal)
        if f['estado'] not in OK:
            for e in ('Informe final del beneficiario','Seguimiento','Cierre','Gestión Documental','UIPPE: expedientes'): skip(e,'Contrato no formalizado.')
        else:
            for e in ('Informe final del beneficiario','Seguimiento','Cierre'):
                key={'Informe final del beneficiario':'informe_final','Seguimiento':'seguimiento','Cierre':'cierre'}[e]
                def consulta(k=key):
                    h=ad.rean.hechos(ad.leer_expediente(c,folder/f'{ETAPAS.index(e)+1:02d}'))
                    return ad.resultado('REUSED','Persistencia previa comprobada.') if h[k] else ad.resultado('NOT_TESTED','Adaptador de escritura de esta etapa todavía no integrado.')
                run(e,consulta)
            for e,modo in [('Gestión Documental','documental'),('UIPPE: expedientes','archivo_uippe')]:
                run(e,lambda m=modo:ad.etapa_final(c,m,folder/f'{ETAPAS.index(e)+1:02d}',False))
        skip('Órgano de Control','Adaptador de queja/respuesta no integrado en el lote.','NOT_TESTED')

    def run(self):
        ad=self.ad
        try:
            for p in self.programas:
                print(f'\n=== AUTO-{self.manifest["lote"]} | {p} ===',flush=True)
                carpeta=self.folder/p; carpeta.mkdir(exist_ok=True)
                cs=[c for c in self.manifest['casos'] if c['programa']==p and (not self.escenario or c['escenario']==self.escenario)]
                ids={c['convocatoria_id'] for c in cs if c.get('convocatoria_id') is not None}
                if len(ids)>1: conv_result=ad.resultado('BLOCKED','El lote contiene convocatorias incompatibles para el programa.')
                else:
                    try: conv_result=ad.convocatoria(p,carpeta/'convocatoria',self.autorizado,next(iter(ids),None))
                    except (Exception,SystemExit) as exc: conv_result=ad.resultado('BLOCKED',str(exc) if isinstance(exc,ad.Bloqueo) else f'Convocatoria no confirmada ({type(exc).__name__}); revisar evidencia.')
                ad.guardar(carpeta/'convocatoria'/'resultado.json',conv_result)
                for c in cs:
                    # No concurrency: each case completes or stops before the next starts.
                    self.caso(c,conv_result,carpeta/c['escenario'].split('-')[-1])
                    if conv_result['estado']=='PASS': conv_result=dict(conv_result,estado='REUSED',detalle='Convocatoria creada en este lote, reutilizada para los demás perfiles.')
                self.hacer({'programa':p},'UIPPE: indicadores',lambda p=p:ad.indicadores.run(p,carpeta/'indicadores'),carpeta/'indicadores')
        finally:
            self.report(); print(f'\nEvidencia: {self.folder}',flush=True)
            print((self.folder/'resumen.md').read_text(encoding='utf-8'),flush=True)
        return int(any(x['estado'] not in OK for x in self.rows))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True); g.add_argument('--nuevo-lote',action='store_true'); g.add_argument('--lote')
    p.add_argument('--programa',type=str.upper,choices=PROGRAMAS); p.add_argument('--excluir',nargs='+',type=str.upper,choices=PROGRAMAS,default=[])
    p.add_argument('--solo-validacion',action='store_true')
    p.add_argument('--escenario',help='Reanudar únicamente un escenario AUTO existente del lote, sin crear cuentas ni convocatorias nuevas para otros perfiles.')
    a=p.parse_args()
    if a.lote and (not re.fullmatch(r'\d{4}',a.lote) or a.lote=='0000'): p.error('Lote de cuatro dígitos, 0001–9999.')
    if a.lote and (a.programa or a.excluir): p.error('Al reanudar se conserva la selección original.')
    if a.escenario and not a.lote: p.error('--escenario requiere --lote existente.')
    if a.nuevo_lote and a.solo_validacion: p.error('--solo-validacion requiere --lote existente.')
    # Verify dependencies before any write.
    import adaptadores_auto as ad
    from cc_automation.areas import usuarios
    u=urlparse(usuarios.BASE_URL)
    if (u.scheme,u.netloc)!=ad.local(): p.error("El módulo de usuarios no apunta al mismo origen local.")
    LOTES.mkdir(parents=True,exist_ok=True)
    with (LOTES/'.lock').open('a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise SystemExit('Otro proceso de lotes está activo.') from None
        if a.nuevo_lote:
            ps=[x for x in PROGRAMAS if (not a.programa or x==a.programa) and x not in a.excluir]
            if not ps: p.error('No quedan programas.')
            lote=siguiente_lote(usuarios.get_existing_users(),LOTES)
            manifest={'lote':lote,'programas':ps,'creado':datetime.now().isoformat(),'casos':casos(ps,lote)}
        else:
            lote=a.lote; path=LOTES/f'AUTO-{lote}'/'lote.json'
            if not path.is_file(): p.error('No existe el manifiesto del lote.')
            manifest=json.loads(path.read_text(encoding='utf-8')); verificar_manifest(manifest,lote)
            if a.escenario and not any(c['escenario']==a.escenario and c.get('solicitud_id') and c.get('convocatoria_id') for c in manifest['casos']): p.error('El escenario debe existir y tener solicitud y convocatoria asignadas en el manifiesto.')
        path=LOTES/f'AUTO-{lote}'/'lote.json'
        autorizado=not a.solo_validacion
        print(f'AUTO-{lote} | {1 if a.escenario else len(manifest["casos"])} perfiles | secuencial | local')
        if autorizado:
            print('Solo se crearán cuentas/expedientes ficticios y convocatorias locales de prueba; se reutilizan las existentes. Se usarán los PDF locales o los rangos de la Gaceta configurados en tu script. No se publican listas colectivas ni se simulan pagos.')
            if input('¿Autorizas estas operaciones y el uso de los PDF locales revisados? [s/N]: ').strip().lower()!='s': return 0
        if a.nuevo_lote:
            path.parent.mkdir(exist_ok=False); guardar(path,manifest)
        return Runner(manifest,path,autorizado,a.escenario).run()

if __name__=='__main__': raise SystemExit(main())
