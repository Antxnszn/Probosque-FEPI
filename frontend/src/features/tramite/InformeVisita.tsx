import { useEffect, useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Marco } from './Convocatorias';
import { PROGRAMAS, abrirArchivo, descargarArchivo, apiTramite, leerCuenta } from './cliente';
import type { Solicitud } from './Solicitudes';
import { TablaEspecies, esEntero, filasEspecie, type FilaEspecie } from './especiesVisita';
import { lineasPlantaRestauracion, mensajePlantaRestauracion } from './restauracionPlanta';

type Documento = { id: number; nombre: string; titulo: string; clase: string };
type Tramo = { concepto?: string; zona?: string; densidad?: string; edad?: string; cobertura?: string; sobrevivencia?: string };
type DatosInforme = Record<string, string | string[] | Tramo[] | FilaEspecie[]>;
type Informe = { version: number; estado: string; fecha_visita: string | null; tecnico: string; observaciones: string; datos: DatosInforme; documentos: number[]; capturista_id: number; registrado_en: string; historial: Informe[] };
type Respuesta = { informe: Informe | null; superficie: { declarada: string | null; geografica: string | null; comprobada: string | null; diferencia: string | null; porcentaje: string | null; observaciones: string; responsable_id: number | null }; documentos: Documento[] };
type Campo = { clave: string; titulo: string; tipo?: 'numero' | 'opcion' | 'poligonos' | 'agua'; condicion?: string };
export const CAMPOS: Record<string, Campo[]> = {
  CC: [{ clave: 'zona_forestal', titulo: 'Zona forestal' }, { clave: 'densidad', titulo: 'Densidad de arbolado (%)', tipo: 'numero' }, { clave: 'edad', titulo: 'Edad de establecimiento (años)', tipo: 'numero' }, { clave: 'cobertura_bosque', titulo: 'Cobertura de bosque natural' }, { clave: 'compensacion_carbono', titulo: 'Otro mecanismo de compensación de carbono', tipo: 'opcion' }, { clave: 'sitios', titulo: 'Sitios medidos', tipo: 'numero' }],
  PSA: [{ clave: 'cuenca_alta', titulo: 'Superficie en cuenca alta (%)', tipo: 'numero' }, { clave: 'cuenca_media', titulo: 'Superficie en cuenca media o baja (%)', tipo: 'numero' }, { clave: 'tala', titulo: 'Tala clandestina', tipo: 'opcion' }, { clave: 'plagas', titulo: 'Plagas o enfermedades', tipo: 'opcion' }, { clave: 'incendio', titulo: 'Incendio esta temporada o la anterior', tipo: 'opcion' }, { clave: 'cambio_suelo', titulo: 'Cambio de uso de suelo forestal', tipo: 'opcion' }, { clave: 'clase_agua', titulo: 'Corriente o cuerpo de agua', tipo: 'agua' }, { clave: 'lluvia', titulo: 'Lluvia del periodo (mm)', tipo: 'numero' }, { clave: 'infiltracion', titulo: 'Infiltración del suelo (mm/h)', tipo: 'numero' }, { clave: 'pendiente', titulo: 'Pendiente (%)', tipo: 'numero' }],
  RHF: [{ clave: 'cobertura_copa', titulo: 'Cobertura de copa (%)', tipo: 'numero' }, { clave: 'sobrevivencia', titulo: 'Sobrevivencia (%)', tipo: 'numero', condicion: 'preservacion_' }, { clave: 'poligonos', titulo: 'Superficie individual de los polígonos (ha), separada por comas', tipo: 'poligonos' }, { clave: 'plantas_vistas', titulo: 'Plantas vistas', tipo: 'numero' }, { clave: 'obras_suelo', titulo: 'Obras de suelo vistas', tipo: 'numero' }],
  PS: [{ clave: 'numero_poligonos', titulo: 'Número de polígonos', tipo: 'numero' }, { clave: 'especies', titulo: 'Especies forestales' }, { clave: 'sobrevivencia', titulo: 'Sobrevivencia (%)', tipo: 'numero', condicion: 'mantenimiento_' }, { clave: 'area_natural', titulo: 'Área natural protegida', tipo: 'opcion' }],
  MFS: [{ clave: 'masa_arbolada', titulo: 'Masa arbolada aprovechable', tipo: 'opcion' }, { clave: 'sobreposicion', titulo: 'Sobreposición', tipo: 'opcion' }, { clave: 'compatibilidad_area', titulo: 'Compatibilidad con el área natural', tipo: 'opcion' }],
};

const TITULOS_TRAMO = { densidad: 'Densidad (%)', edad: 'Edad (años)', cobertura: 'Cobertura arbolada o de bosque natural (%)', sobrevivencia: 'Sobrevivencia (%)' };
const CONCEPTOS: Record<string, string> = { templado: 'Bosque templado', tropical: 'Bosque tropical caducifolio', semiarida: 'Vegetación semiárida', maderable: 'Plantación maderable', navideno: 'Plantación navideña', reforestacion: 'Reforestación' };
export function nombreConcepto(clave?: string) { return CONCEPTOS[clave || ''] || clave || 'Sin concepto'; }
export function valorCampo(valor: DatosInforme[string] | undefined): string {
  return Array.isArray(valor) ? valor.map(x => typeof x === 'string' ? x : JSON.stringify(x)).join(', ') : valor || '';
}
export function prepararDatos(datos: DatosInforme): DatosInforme {
  const preparados = structuredClone(datos);
  if (typeof preparados.poligonos === 'string') preparados.poligonos = preparados.poligonos.split(',').map(x => x.trim()).filter(Boolean);
  return preparados;
}
function medicionRestauracion(datos: DatosInforme): Record<string, string> {
  const plano: Record<string, string> = {};
  if (typeof datos.cobertura_copa === 'string') plano.cobertura_copa = datos.cobertura_copa;
  if (typeof datos.zona_climatica === 'string') plano.zona_climatica = datos.zona_climatica;
  if (Array.isArray(datos.tramos)) {
    datos.tramos.forEach((tramo) => {
      if (!tramo || typeof tramo === 'string') return;
      const anio = String(tramo.concepto || '').match(/^preservacion_(2023|2024|2025)$/);
      if (anio && tramo.zona) plano[`rhf_${anio[1]}_zona`] = tramo.zona;
    });
  }
  return plano;
}

function zonaInforme(datos: DatosInforme, anio: string) {
  if (!Array.isArray(datos.tramos)) return '';
  const tramo = datos.tramos.find((item) => item && typeof item !== 'string' && item.concepto === `preservacion_${anio}`);
  return tramo && typeof tramo !== 'string' ? tramo.zona || '' : '';
}

export function formatearValor(valor: DatosInforme[string]): string {
  if (!Array.isArray(valor)) return valor;
  return valor.map(x => typeof x === 'string' ? x : Object.entries(x).map(([k, v]) => `${k === 'concepto' ? 'Formación o concepto' : k}: ${k === 'concepto' ? nombreConcepto(String(v)) : v}`).join(', ')).join('; ');
}

export function InformeVisita() {
  const { id } = useParams();
  const cuenta = leerCuenta();
  const [fila, setFila] = useState<Solicitud | null>(null);
  const [respuesta, setRespuesta] = useState<Respuesta | null>(null);
  const [fecha, setFecha] = useState(''); const [tecnico, setTecnico] = useState(''); const [observaciones, setObservaciones] = useState('');
  const [datos, setDatos] = useState<DatosInforme>({}); const [documentos, setDocumentos] = useState<number[]>([]);
  const [error, setError] = useState(''); const [mensaje, setMensaje] = useState('');
  const editable = cuenta?.puesto === 'delegacion' && fila?.delegacion === cuenta.delegacion && fila.estado === 'recibida';
  function cargar(r: Respuesta) {
    setRespuesta(r); const inf = r.informe; setFecha(inf?.fecha_visita || ''); setTecnico(inf?.tecnico || ''); setObservaciones(inf?.observaciones || '');
    setDatos(structuredClone(inf?.datos || {})); setDocumentos(inf?.documentos || []);
  }
  useEffect(() => { Promise.all([apiTramite<Solicitud>(`/solicitudes/${id}`), apiTramite<Respuesta>(`/solicitudes/${id}/informe-visita`)]).then(([s, r]) => { setFila(s); cargar(r); }).catch(e => setError(e.message)); }, [id]);
  async function guardar(estado: string) {
    setError(''); setMensaje('');
    try {
      const preparados = prepararDatos(datos);
      if (fila?.programa === 'RHF') {
        const planta = mensajePlantaRestauracion(fila.datos_tecnicos || {}, medicionRestauracion(preparados));
        if (planta) {
          setError(planta);
          return;
        }
      }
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
        {campos.map(c => <label className="campo" key={c.clave}>{c.titulo}{c.tipo === 'opcion' || c.tipo === 'agua' ? <select disabled={!editable} value={valorCampo(datos[c.clave])} onChange={e => setDatos({ ...datos, [c.clave]: e.target.value })}><option value="">Sin registrar</option>{c.tipo === 'agua' ? <><option value="permanente">Río o arroyo permanente</option><option value="intermitente">Presa, lago, laguna, bordo o corriente intermitente</option><option value="ninguno">Ninguno</option></> : <><option value="si">Sí</option><option value="no">No</option><option value="no_aplica">No aplica</option><option value="sin_determinar">Sin determinar</option></>}</select> : <input type={c.tipo === 'numero' ? 'number' : 'text'} step={c.clave === 'sitios' ? '1' : 'any'} min="0" inputMode={c.clave === 'sitios' ? 'numeric' : undefined} disabled={!editable} value={valorCampo(datos[c.clave])} onChange={e => { if (c.clave === 'sitios' && !esEntero(e.target.value)) return; setDatos({ ...datos, [c.clave]: e.target.value }); }} />}</label>)}
        {Array.isArray(datos.tramos) && datos.tramos.length ? <section><h3>Mediciones por formación o concepto</h3>{(datos.tramos as Tramo[]).map((tramo, indice) => <div className="tramo" key={indice}>
          <strong>{nombreConcepto(tramo.concepto)}{tramo.zona ? ` · ${tramo.zona}` : ''}</strong>
          {(['densidad', 'edad', 'cobertura', 'sobrevivencia'] as const).filter(clave => clave in tramo || (fila.programa === 'PSA' && clave === 'cobertura')).map(clave => <label className="campo" key={clave}>{TITULOS_TRAMO[clave]}<input type="number" min="0" step="any" value={tramo[clave] ?? ''} disabled={!editable} onChange={e => setDatos(actual => ({ ...actual, tramos: (actual.tramos as Tramo[]).map((item, i) => i === indice ? { ...item, [clave]: e.target.value } : item) }))} /></label>)}
        </div>)}</section> : null}
        {fila.programa === 'CC' ? <>
          <TablaEspecies modo="carbono" disabled={!editable} filas={filasEspecie(datos.inventario, 'carbono')} onChange={(filas) => setDatos({ ...datos, inventario: filas })} />
          <p className="nota">Cada fila es una especie del predio. Esas filas, los sitios y la superficie alimentan las toneladas. La tonelada no se escribe aquí.</p>
        </> : null}
        {fila.programa === 'PSA' ? <p className="nota">La lluvia, la infiltración y la pendiente, con la cuenca y el polígono, alimentan el volumen infiltrado. El metro cúbico no se escribe aquí.</p> : null}
        {fila.programa === 'RHF' ? <>
          <p className="nota">El número de plantas y de obras vistas queda en esta medición. No es un umbral de la convocatoria. La planta del diagnóstico no se escribe: sale de la cobertura y de la zona.</p>
          {['modalidad_dos', 'bosques_agua'].some((clave) => Number(fila.datos_tecnicos?.[clave] || 0) > 0) ? <label className="campo">Zona climática del predio<select disabled={!editable} value={typeof datos.zona_climatica === 'string' ? datos.zona_climatica : ''} onChange={(evento) => setDatos({ ...datos, zona_climatica: evento.target.value })}><option value="">Sin registrar</option><option value="templada">Templada</option><option value="calida">Cálida</option></select></label> : null}
          {['2023', '2024', '2025'].filter((anio) => Number(fila.datos_tecnicos?.[`preservacion_${anio}`] || 0) > 0).map((anio) => <label className="campo" key={anio}>Zona climática de la preservación {anio}<select disabled={!editable} value={zonaInforme(datos, anio)} onChange={(evento) => {
            const zona = evento.target.value;
            const actuales = Array.isArray(datos.tramos) ? datos.tramos.filter((item) => item && typeof item !== 'string') : [];
            const resto = actuales.filter((item) => item.concepto !== `preservacion_${anio}`);
            const previo = actuales.find((item) => item.concepto === `preservacion_${anio}`) || { concepto: `preservacion_${anio}` };
            setDatos({ ...datos, tramos: [...resto, { ...previo, concepto: `preservacion_${anio}`, zona }] });
          }}><option value="">Sin registrar</option><option value="templada">Templada</option><option value="calida">Cálida</option></select></label>)}
          {lineasPlantaRestauracion(fila.datos_tecnicos || {}, medicionRestauracion(datos)).map((linea) => <label className="campo" key={linea.etiqueta}>{linea.etiqueta}<input value={linea.valor} readOnly /></label>)}
        </> : null}
        {fila.programa === 'PS' ? <>
          <TablaEspecies modo="plantas" disabled={!editable} filas={filasEspecie(datos.inventario, 'plantas')} onChange={(filas) => setDatos({ ...datos, inventario: filas })} />
          <p className="nota">Cada fila es una especie y sus plantas vistas. Los empleos no se anotan aquí.</p>
        </> : null}
        {fila.programa === 'RHF' && datos.poligonos ? <p>Número de polígonos: {valorCampo(datos.poligonos).split(',').filter(x => x.trim()).length}</p> : null}
        {respuesta.informe ? <p>Capturista: {respuesta.informe.capturista_id} · Registro: {new Date(respuesta.informe.registrado_en).toLocaleString('es-MX', { timeZone: 'America/Mexico_City' })}</p> : null}
        {respuesta.informe?.historial?.length ? <details><summary>Historial de modificaciones</summary>{respuesta.informe.historial.map(h => <div key={h.version}><p>Versión {h.version} · {h.estado} · {h.registrado_en} · Capturista {h.capturista_id}</p><p>Fecha efectiva: {h.fecha_visita || 'No disponible'} · Técnico: {h.tecnico || 'No disponible'} · Observaciones: {h.observaciones || 'Sin observaciones'}</p><ul>{Object.entries(h.datos || {}).map(([clave, valor]) => <li key={clave}>{(CAMPOS[fila.programa] || []).find(c => c.clave === clave)?.titulo || clave}: {formatearValor(valor)}</li>)}</ul><p>Documentos asociados: {h.documentos?.join(', ') || 'Ninguno'}</p></div>)}</details> : null}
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
