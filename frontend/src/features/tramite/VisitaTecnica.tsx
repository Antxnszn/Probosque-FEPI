import { useEffect, useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Marco } from './Convocatorias';
import { PROGRAMAS, abrirArchivo, descargarArchivo, apiTramite, leerCuenta } from './cliente';
import type { Solicitud } from './Solicitudes';

export function VisitaTecnica() {
  const { id } = useParams();
  const [fila, setFila] = useState<Solicitud | null>(null);
  const [fecha, setFecha] = useState('');
  const [lugar, setLugar] = useState('');
  const [hora, setHora] = useState('');
  const [tecnico, setTecnico] = useState('');
  const [indicaciones, setIndicaciones] = useState('');
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const cuenta = leerCuenta();
  useEffect(() => {
    apiTramite<Solicitud>(`/solicitudes/${id}`).then((solicitud) => {
      setFila(solicitud); setFecha(solicitud.fecha_visita || ''); setLugar(solicitud.lugar_visita || '');
      setHora(solicitud.cita_visita?.hora || ''); setTecnico(solicitud.cita_visita?.tecnico || ''); setIndicaciones(solicitud.cita_visita?.indicaciones || '');
    }).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudo consultar la visita'));
  }, [id]);
  const editable = cuenta?.clase === 'personal' && cuenta.puesto === 'area_tecnica' && !!fila && fila.programa !== 'MFS' && ['recibida', 'dictaminada_juridico', 'dictaminada_tecnico'].includes(fila.estado);
  async function guardar(evento: FormEvent) {
    evento.preventDefault(); setOcupado(true); setError('');
    try { setFila(await apiTramite<Solicitud>(`/solicitudes/${id}/visita`, { method: 'PUT', body: JSON.stringify({ fecha, lugar, hora, tecnico, indicaciones }) })); }
    catch (causa) { setError(causa instanceof Error ? causa.message : 'No se pudo guardar la visita'); }
    finally { setOcupado(false); }
  }
  const doc = fila?.cita_visita?.comprobante_id;
  const titular = fila?.personas.find((p) => p.papel === 'titular') || fila?.personas.find((p) => p.papel === 'denominacion');
  const solicitante = titular ? [titular.nombre, titular.primer_apellido, titular.segundo_apellido].filter(Boolean).join(' ') : 'No disponible';
  const ruta = `/api/tramite/v1/solicitudes/${id}/archivos/${doc}`;
  return <Marco programa={fila?.programa}>
    {error ? <p className="aviso">{error}</p> : null}
    {fila ? <>
      <section className="bloque"><h2>Visita técnica</h2>
        {fila.programa === 'MFS' ? <p>Este programa no utiliza la cita de campo. Se conservan los antecedentes disponibles.</p> : null}
        <p>Folio: {fila.folio || 'Sin folio'} · Programa: {PROGRAMAS[fila.programa] || fila.programa}</p>
        <p>Predio: {fila.nombre_predio || 'Sin predio'} · Solicitante: {solicitante}</p>
        <p>Municipio: {fila.municipio} · Delegación: {fila.delegacion}</p>
        {editable ? <form onSubmit={guardar}>
          <label className="campo">Fecha de visita<input type="date" value={fecha} onChange={e => setFecha(e.target.value)} required /></label>
          <label className="campo">Lugar de encuentro<input value={lugar} onChange={e => setLugar(e.target.value)} required maxLength={200} /></label>
          <label className="campo">Hora (opcional)<input type="time" value={hora} onChange={e => setHora(e.target.value)} /></label>
          <label className="campo">Técnico asignado (opcional)<input value={tecnico} onChange={e => setTecnico(e.target.value)} /></label>
          <label className="campo">Indicaciones adicionales (opcionales)<textarea value={indicaciones} onChange={e => setIndicaciones(e.target.value)} /></label>
          <button className="btn btn-primary" disabled={ocupado}>Guardar programación</button>
        </form> : <p>Fecha: {fila.fecha_visita || 'No disponible'} · Lugar: {fila.lugar_visita || 'No disponible'} · Hora: {hora || 'No indicada'} · Técnico: {tecnico || 'No indicado'} · Indicaciones: {indicaciones || 'Sin indicaciones'}</p>}
      </section>
      <section className="bloque"><h2>Comprobante de visita</h2>
        <p>{doc ? 'Disponible — comprobante provisional pendiente de validación institucional.' : 'No hay comprobante independiente disponible; la fecha y lugar de recepción son antecedentes.'}</p>
        {doc ? <><button type="button" className="btn btn-outline" onClick={() => abrirArchivo(ruta)}>Consultar comprobante</button> <button type="button" className="btn btn-outline" onClick={() => descargarArchivo(ruta, 'comprobante-visita.pdf')}>Descargar PDF</button></> : null}
        {fila.cita_visita?.historial?.length ? <details><summary>Antecedentes de programación</summary>{fila.cita_visita.historial.map((v, n) => <p key={n}>{v.fecha || 'Sin fecha'} · {v.lugar || 'Sin lugar'} {v.comprobante_id ? <button type="button" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${id}/archivos/${v.comprobante_id}`)}>Consultar comprobante anterior</button> : null}</p>)}</details> : null}
      </section>
      <Link to={`/tramite/solicitudes/${id}`}>Volver al expediente</Link>
    </> : null}
  </Marco>;
}
