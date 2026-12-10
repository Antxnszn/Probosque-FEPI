import { useEffect, useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Marco } from './Convocatorias';
import { PROGRAMAS, abrirArchivo, descargarArchivo, apiTramite, leerCuenta } from './cliente';
import type { Solicitud } from './Solicitudes';

type Documento = { id: number; nombre: string; titulo: string; clase: string };
type Informe = { version: number; estado: string; fecha_visita: string | null; tecnico: string; observaciones: string; datos: Record<string, string | string[]>; documentos: number[]; capturista_id: number; registrado_en: string; historial: Informe[] };
type Respuesta = { informe: Informe | null; superficie: { declarada: string | null; geografica: string | null; comprobada: string | null; diferencia: string | null; porcentaje: string | null; observaciones: string; responsable_id: number | null }; documentos: Documento[] };
type Campo = { clave: string; titulo: string; tipo?: 'numero' | 'opcion' | 'poligonos'; condicion?: string };
export const CAMPOS: Record<string, Campo[]> = {
  CC: [{ clave: 'zona_forestal', titulo: 'Zona forestal' }, { clave: 'densidad', titulo: 'Densidad de arbolado (%)', tipo: 'numero' }, { clave: 'edad', titulo: 'Edad de establecimiento (años)', tipo: 'numero' }, { clave: 'cobertura_bosque', titulo: 'Cobertura de bosque natural' }, { clave: 'compensacion_carbono', titulo: 'Otro mecanismo de compensación de carbono', tipo: 'opcion' }],
  PSA: [{ clave: 'zona_forestal', titulo: 'Cobertura o zona forestal' }, { clave: 'cobertura_forestal', titulo: 'Cobertura forestal (%)', tipo: 'numero' }, { clave: 'cuerpo_agua', titulo: 'Corriente o cuerpo de agua', tipo: 'opcion' }, { clave: 'tipo_cuerpo_agua', titulo: 'Tipo de corriente o cuerpo de agua' }, { clave: 'tala', titulo: 'Evidencia de tala', tipo: 'opcion' }, { clave: 'cambio_suelo', titulo: 'Cambio de uso de suelo', tipo: 'opcion' }],
  RHF: [{ clave: 'cobertura_copa', titulo: 'Cobertura de copa (%)', tipo: 'numero' }, { clave: 'sobrevivencia', titulo: 'Sobrevivencia (%)', tipo: 'numero', condicion: 'preservacion_' }, { clave: 'poligonos', titulo: 'Superficie individual de los polígonos (ha), separada por comas', tipo: 'poligonos' }],
  PS: [{ clave: 'numero_poligonos', titulo: 'Número de polígonos', tipo: 'numero' }, { clave: 'especies', titulo: 'Especies forestales' }, { clave: 'sobrevivencia', titulo: 'Sobrevivencia (%)', tipo: 'numero', condicion: 'mantenimiento_' }, { clave: 'area_natural', titulo: 'Área natural protegida', tipo: 'opcion' }],
  MFS: [{ clave: 'masa_arbolada', titulo: 'Masa arbolada aprovechable', tipo: 'opcion' }, { clave: 'sobreposicion', titulo: 'Sobreposición', tipo: 'opcion' }, { clave: 'compatibilidad_area', titulo: 'Compatibilidad con el área natural', tipo: 'opcion' }],
};

export function InformeVisita() {
  const { id } = useParams();
  const cuenta = leerCuenta();
  const [fila, setFila] = useState<Solicitud | null>(null);
  const [respuesta, setRespuesta] = useState<Respuesta | null>(null);
  const [fecha, setFecha] = useState(''); const [tecnico, setTecnico] = useState(''); const [observaciones, setObservaciones] = useState('');
  const [datos, setDatos] = useState<Record<string, string>>({}); const [documentos, setDocumentos] = useState<number[]>([]);
  const [error, setError] = useState(''); const [mensaje, setMensaje] = useState('');
  const editable = cuenta?.puesto === 'delegacion' && fila?.delegacion === cuenta.delegacion && fila.estado === 'recibida';
  function cargar(r: Respuesta) {
    setRespuesta(r); const inf = r.informe; setFecha(inf?.fecha_visita || ''); setTecnico(inf?.tecnico || ''); setObservaciones(inf?.observaciones || '');
    setDatos(Object.fromEntries(Object.entries(inf?.datos || {}).map(([k, v]) => [k, Array.isArray(v) ? v.join(', ') : v]))); setDocumentos(inf?.documentos || []);
  }
  useEffect(() => { Promise.all([apiTramite<Solicitud>(`/solicitudes/${id}`), apiTramite<Respuesta>(`/solicitudes/${id}/informe-visita`)]).then(([s, r]) => { setFila(s); cargar(r); }).catch(e => setError(e.message)); }, [id]);
  async function guardar(estado: string) {
    setError(''); setMensaje('');
    try {
      const preparados: Record<string, string | string[]> = { ...datos };
      if (preparados.poligonos && typeof preparados.poligonos === 'string') preparados.poligonos = preparados.poligonos.split(',').map(x => x.trim());
      const r = await apiTramite<Respuesta>(`/solicitudes/${id}/informe-visita`, { method: 'PUT', body: JSON.stringify({ version: respuesta?.informe?.version || 0, estado, fecha_visita: fecha || null, tecnico, observaciones, datos: preparados, documentos }) });
      cargar(r); setMensaje('Informe guardado.');
    } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo guardar'); }
  }
  async function subirPoligono(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setError(''); setMensaje('');
    try {
      const r = await apiTramite<Respuesta>(`/solicitudes/${id}/informe-visita/shapefile`, { method: 'POST', body: new FormData(e.currentTarget) });
      const s = await apiTramite<Solicitud>(`/solicitudes/${id}`);
      setFila(s); cargar(r); setMensaje('Polígono de campo guardado.');
    } catch (ex) { setError(ex instanceof Error ? ex.message : 'No se pudo guardar el polígono'); }
  }
  async function adjuntar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setError(''); const formulario = e.currentTarget;
    try { const f = new FormData(formulario); const r = await apiTramite<Respuesta>(`/solicitudes/${id}/informe-visita/documentos`, { method: 'POST', body: f }); setRespuesta(r); setMensaje('Documento guardado. Selecciónalo para asociarlo al informe.'); formulario.reset(); }
    catch (ex) { setError(ex instanceof Error ? ex.message : 'No se pudo adjuntar'); }
  }
  const titular = fila?.personas.find(p => p.papel === 'titular' || p.papel === 'denominacion');
  const superficie = respuesta?.superficie;
  const valor = (x: string | null | undefined) => x ?? 'No disponible';
  const campos = (CAMPOS[fila?.programa || ''] || []).filter(c => !c.condicion || Object.entries(fila?.datos_tecnicos || {}).some(([k, v]) => k.startsWith(c.condicion!) && v && Number(v) > 0));
  return <Marco programa={fila?.programa}><h1>{fila?.programa === 'MFS' ? 'Informe de revisión de gabinete' : 'Informe de visita técnica'}</h1>
    {error ? <p role="alert">{error}</p> : null}{mensaje ? <p role="status">{mensaje}</p> : null}
    {fila && respuesta ? <>
      <section className="bloque"><h2>Identificación</h2><p>Folio: {fila.folio || 'No disponible'} · Programa: {PROGRAMAS[fila.programa] || fila.programa}</p><p>Modalidad: {Object.entries(fila.datos_tecnicos || {}).filter(([k, v]) => /modalidad|preservacion|mantenimiento/.test(k) && v && Number(v) > 0).map(([k, v]) => `${k.replaceAll('_', ' ')}: ${v}`).join(', ') || 'No disponible'}</p><p>Solicitante: {titular ? [titular.nombre, titular.primer_apellido, titular.segundo_apellido].filter(Boolean).join(' ') : 'No disponible'} · Predio: {fila.nombre_predio || 'No disponible'}</p><p>Municipio: {fila.municipio} · Delegación: {fila.delegacion} · Fecha programada: {fila.fecha_visita || 'No disponible'}</p></section>
      <section className="bloque"><h2>Polígono de campo</h2><p>Superficie del polígono: {fila.tiene_poligono ? `${fila.superficie_ha} ha` : 'Sin polígono'}.</p>
        {editable ? <form onSubmit={subirPoligono}><label className="campo">Archivo .shp<input name="shp" type="file" accept=".shp" required /></label><label className="campo">Archivo .shx<input name="shx" type="file" accept=".shx" required /></label><label className="campo">Archivo .dbf<input name="dbf" type="file" accept=".dbf" required /></label><button type="submit">Subir polígono</button></form> : null}
      </section>
      <section className="bloque"><h2>Superficie</h2><p>Declarada: {valor(superficie?.declarada)} ha · Geográfica: {valor(superficie?.geografica)} ha · Comprobada: {valor(superficie?.comprobada)} ha</p><p>Diferencia: {valor(superficie?.diferencia)} ha · Diferencia porcentual: {valor(superficie?.porcentaje)} %</p><p>Observaciones: {superficie?.observaciones || 'Sin observaciones'} · Responsable: {fila.validacion_superficie?.responsable_nombre || 'No disponible'}</p>{editable ? <Link to={`/tramite/solicitudes/${id}`}>Registrar o consultar la validación de superficie</Link> : null}</section>
      <section className="bloque"><h2>Información {fila.programa === 'MFS' ? 'de gabinete' : 'de campo'}</h2><p>Estado: {respuesta.informe?.estado || 'Pendiente'}</p>
        {fila.programa !== 'MFS' ? <label className="campo">Fecha efectiva de visita<input type="date" value={fecha} disabled={!editable} onChange={e => setFecha(e.target.value)} /></label> : null}
        <label className="campo">Técnico que realizó {fila.programa === 'MFS' ? 'la revisión' : 'la inspección'}<input value={tecnico} disabled={!editable} onChange={e => setTecnico(e.target.value)} /></label>
        <label className="campo">Observaciones<textarea value={observaciones} disabled={!editable} onChange={e => setObservaciones(e.target.value)} /></label>
        {campos.map(c => <label className="campo" key={c.clave}>{c.titulo}{c.tipo === 'opcion' ? <select disabled={!editable} value={datos[c.clave] || ''} onChange={e => setDatos({ ...datos, [c.clave]: e.target.value })}><option value="">Sin registrar</option><option value="si">Sí</option><option value="no">No</option><option value="no_aplica">No aplica</option><option value="sin_determinar">Sin determinar</option></select> : <input type={c.tipo === 'numero' ? 'number' : 'text'} step="any" min="0" disabled={!editable} value={datos[c.clave] || ''} onChange={e => setDatos({ ...datos, [c.clave]: e.target.value })} />}</label>)}
        {fila.programa === 'RHF' && datos.poligonos ? <p>Número de polígonos: {datos.poligonos.split(',').filter(x => x.trim()).length}</p> : null}
        {respuesta.informe ? <p>Capturista: {respuesta.informe.capturista_id} · Registro: {new Date(respuesta.informe.registrado_en).toLocaleString('es-MX', { timeZone: 'America/Mexico_City' })}</p> : null}
        {respuesta.informe?.historial?.length ? <details><summary>Historial de modificaciones</summary>{respuesta.informe.historial.map(h => <div key={h.version}><p>Versión {h.version} · {h.estado} · {h.registrado_en} · Capturista {h.capturista_id}</p><p>Fecha efectiva: {h.fecha_visita || 'No disponible'} · Técnico: {h.tecnico || 'No disponible'} · Observaciones: {h.observaciones || 'Sin observaciones'}</p><ul>{Object.entries(h.datos || {}).map(([clave, valor]) => <li key={clave}>{(CAMPOS[fila.programa] || []).find(c => c.clave === clave)?.titulo || clave}: {Array.isArray(valor) ? valor.join(', ') : valor}</li>)}</ul><p>Documentos asociados: {h.documentos?.join(', ') || 'Ninguno'}</p></div>)}</details> : null}
      </section>
      <section className="bloque"><h2>Documentación</h2><p>Los documentos anteriores se conservan. Selecciona los que correspondan a este informe.</p>
        {respuesta.documentos.filter(d => d.clase === 'minuta_visita').map(d => <div key={d.id}>{d.titulo || 'Minuta'}: {d.nombre} <button type="button" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${id}/archivos/${d.id}`)}>Consultar</button> <button type="button" onClick={() => descargarArchivo(`/api/tramite/v1/solicitudes/${id}/archivos/${d.id}`, d.nombre)}>Descargar</button></div>)}
        {respuesta.documentos.filter(d => d.clase !== 'minuta_visita').map(d => <div key={d.id}>{editable ? <input type="checkbox" aria-label={`Asociar ${d.nombre}`} checked={documentos.includes(d.id)} onChange={e => setDocumentos(e.target.checked ? [...documentos, d.id] : documentos.filter(x => x !== d.id))} /> : null} {d.titulo || d.clase}: {d.nombre} <button type="button" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${id}/archivos/${d.id}`)}>Consultar</button> <button type="button" onClick={() => descargarArchivo(`/api/tramite/v1/solicitudes/${id}/archivos/${d.id}`, d.nombre)}>Descargar</button></div>)}
        {editable ? <form onSubmit={adjuntar}><label className="campo">Diagnóstico o reporte<input name="archivo" type="file" accept="application/pdf" required /></label><input type="hidden" name="tipo" value="diagnostico" /><button type="submit">Adjuntar diagnóstico</button></form> : null}
      </section>
      {editable ? <div className="acciones"><button type="button" onClick={() => guardar('borrador')}>Guardar borrador</button><button type="button" onClick={() => guardar('finalizado')}>Finalizar informe</button></div> : null}
      <Link to={`/tramite/solicitudes/${id}`}>Volver al expediente</Link>
    </> : null}
  </Marco>;
}
