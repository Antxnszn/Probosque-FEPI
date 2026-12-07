import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useLocation, useParams } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { abrirArchivo, apiTramite, leerCuenta, PROGRAMAS } from './cliente';
import { Lectura, type Convocatoria, type Solicitud } from './Solicitudes';

type Resultado = 'aprobada' | 'lista_espera' | 'no_aprobada';
type Resolucion = { resultado: Resultado; sesion: string; acuerdo: string; fecha_resolucion: string; motivo: string; observaciones: string; documento_id: number; usuario_id: number; usuario_nombre?: string; creado_en: string };
type Expediente = Solicitud & { nombre_solicitante: string; resolucion: Resolucion | null; resultados_permitidos: Resultado[] };
const nombres: Record<Resultado, string> = { aprobada: 'Aprobada con asignación de recursos', lista_espera: 'Aprobada sin asignación de recursos — lista de espera', no_aprobada: 'No aprobada' };
const mensaje = (error: unknown) => error instanceof Error ? error.message : 'No se pudo completar la operación';

function textoDictamen(valor: string | undefined, favorable: string, contrario: string) {
  if (valor === favorable) return favorable === 'procedente' ? 'Procedente' : 'Factible';
  if (valor === contrario) return contrario === 'no_procedente' ? 'No procedente' : 'No factible';
  return 'Pendiente';
}

function Permitido({ children }: { children: ReactNode }) {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== 'comite') return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

function usarBandeja() {
  const [filas, setFilas] = useState<Expediente[]>([]);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  useEffect(() => { if (leerCuenta()?.puesto === 'comite') apiTramite<Expediente[]>('/comite/solicitudes').then(setFilas).catch(e => setError(mensaje(e))).finally(() => setCargando(false)); }, []);
  return { filas, error, cargando };
}

function Tabla({ filas }: { filas: Expediente[] }) {
  return <div className="tabla" style={{ overflowX: 'auto' }}><table><thead><tr><th>Folio</th><th>Solicitante y predio</th><th>Programa</th><th>Jurídico</th><th>Técnico</th><th>Resolución</th><th>Acciones</th></tr></thead><tbody>
    {filas.map(f => <tr key={f.id}><td>{f.folio || 'Sin folio'}</td><td>{f.nombre_solicitante}<br />{f.nombre_predio || 'Sin predio'}</td><td>{PROGRAMAS[f.programa] || f.programa}</td><td>{textoDictamen(f.dictamen_juridico, 'procedente', 'no_procedente')}</td><td>{textoDictamen(f.dictamen_tecnico, 'factible', 'no_factible')}</td><td>{f.resolucion ? nombres[f.resolucion.resultado] : 'Sin resolución'}</td><td><Link className="btn btn-outline" style={{ margin: '8px 0' }} to={`/tramite/comite/${f.id}`}>Expediente</Link></td></tr>)}
  </tbody></table>{filas.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay solicitudes en esta sección.</p> : null}</div>;
}

export function BandejaComite() {
  const { filas, error, cargando } = usarBandeja();
  return <Permitido><h1>Bandeja del Comité</h1><p className="subtitle">En esta pantalla se consultan los expedientes con folio y se registra la resolución del comité.</p>{error ? <p className="aviso">{error}</p> : cargando ? <p>Cargando solicitudes...</p> : <Tabla filas={filas} />}</Permitido>;
}

function porConvocatoria(filas: Expediente[]) {
  const grupos = new Map<number, Expediente[]>();
  for (const fila of filas) {
    grupos.set(fila.convocatoria_id, [...(grupos.get(fila.convocatoria_id) || []), fila]);
  }
  return [...grupos.entries()];
}

function PublicarListas({ filas }: { filas: Expediente[] }) {
  const [titulos, setTitulos] = useState<Record<number, string>>({});
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(0);
  const grupos = porConvocatoria(filas);

  useEffect(() => {
    for (const [id] of grupos) {
      apiTramite<Convocatoria>(`/convocatorias/${id}`).then((dato) => {
        setTitulos((previo) => ({ ...previo, [id]: dato.titulo }));
      }).catch(() => undefined);
    }
  }, [filas]);

  async function publicar(id: number) {
    setOcupado(id);
    setError('');
    try {
      await apiTramite(`/comite/convocatorias/${id}/publicar`, { method: 'POST' });
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setOcupado(0);
    }
  }

  return (
    <>
      {grupos.map(([id]) => (
        <section className="bloque" key={id}>
          <h2>{titulos[id] || `Convocatoria ${id}`}</h2>
          <div className="acciones" style={{ marginTop: 14 }}>
            <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/comite/convocatorias/${id}/lista`).catch((causa) => setError(mensaje(causa)))}>Descargar PDF</button>
            <button type="button" className="btn btn-primary" disabled={ocupado === id} onClick={() => publicar(id)}>{ocupado === id ? 'Enviando...' : 'Publicar en la convocatoria'}</button>
          </div>
        </section>
      ))}
      {error ? <p className="aviso">{error}</p> : null}
    </>
  );
}

export function ResultadosComite() {
  const { filas, error, cargando } = usarBandeja();
  return <Permitido><h1>Resultados del Comité</h1><p className="subtitle">En esta pantalla se leen las tres listas y el PDF que se envía a la convocatoria.</p>{error ? <p className="aviso">{error}</p> : cargando ? <p>Cargando resultados...</p> : <><PublicarListas filas={filas} />{(Object.keys(nombres) as Resultado[]).map(r => <section className="bloque" key={r}><h2>{nombres[r]}</h2><Tabla filas={filas.filter(f => f.resolucion?.resultado === r)} /></section>)}</>}</Permitido>;
}

export function ExpedienteComite() {
  const { id } = useParams();
  const location = useLocation();
  const [fila, setFila] = useState<Expediente | null>(null);
  const [convocatoria, setConvocatoria] = useState<Convocatoria | null>(null);
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  async function cargar() {
    const dato = await apiTramite<Expediente>(`/comite/solicitudes/${id}`);
    setFila(dato);
    const convocatoriaDato = await apiTramite<Convocatoria>(`/convocatorias/${dato.convocatoria_id}`);
    setConvocatoria(convocatoriaDato);
  }
  useEffect(() => { if (leerCuenta()?.puesto === 'comite') cargar().catch(e => setError(mensaje(e))); }, [id]);
  useEffect(() => { if (fila && location.hash === '#resolucion') document.getElementById('resolucion')?.scrollIntoView(); }, [fila, location.hash]);
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault(); setOcupado(true); setError('');
    try { await apiTramite(`/comite/solicitudes/${id}/resolucion`, { method: 'POST', body: new FormData(evento.currentTarget) }); await cargar(); }
    catch (e) { setError(mensaje(e)); } finally { setOcupado(false); }
  }
  return <Permitido><Link to="/tramite/comite">Volver a la bandeja</Link><h1>Expediente {fila?.folio || ''}</h1>{error ? <p className="aviso" role="alert">{error}</p> : null}
    {fila ? <><p className="subtitle">{fila.nombre_solicitante} · {fila.nombre_predio}</p>
      {convocatoria ? <Lectura solicitud={fila} convocatoria={convocatoria} /> : <p className="nota">No fue posible cargar los datos de la convocatoria.</p>}
      <section className="bloque"><h2>Datos generales registrados</h2>{fila.personas.map((p, i) => <details key={i}><summary>{p.papel}: {p.nombre}</summary><dl>{Object.entries(p).filter(([k, v]) => k !== 'id' && v !== null && v !== '').map(([k, v]) => <div key={k}><dt>{k.replaceAll('_', ' ')}</dt><dd>{typeof v === 'boolean' ? (v ? 'Sí' : 'No') : String(v)}</dd></div>)}</dl></details>)}</section>
      <section className="bloque"><h2>Historial y trazabilidad disponible</h2><p>Creación: {fila.creado_en || 'No registrada'}</p><p>Envío: {fila.entregado_en || 'No registrado'}</p><p>Recepción: {fila.fecha_recepcion || 'No registrada'}</p><p>Última modificación: {fila.modificado_en || 'No registrada'}</p><p>Los eventos sin fecha registrada no se muestran como historial.</p></section>
      <section className="bloque" id="resolucion"><h2>Resolución del Comité</h2>{fila.resolucion ? <><p className="estado">{nombres[fila.resolucion.resultado]}</p><p>Sesión: {fila.resolucion.sesion} · Acuerdo: {fila.resolucion.acuerdo}</p><p>Fecha: {fila.resolucion.fecha_resolucion}</p><p>Motivo y fundamento: {fila.resolucion.motivo}</p><p>Observaciones: {fila.resolucion.observaciones || 'Sin observaciones'}</p><p>Responsable: {fila.resolucion.usuario_nombre || 'Comité'} · Registro: {fila.resolucion.creado_en}</p><button className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${fila.resolucion!.documento_id}`).catch(e => setError(mensaje(e)))}>Consultar evidencia</button></> : fila.resultados_permitidos.length === 0 ? <p className="nota">Pendiente de dictaminación. No se puede registrar una resolución.</p> : <form onSubmit={guardar}>
        <p className="nota">El acuerdo queda en el expediente de quien solicitó.</p><div className="opciones">{(Object.keys(nombres) as Resultado[]).map(r => <label className="opcion" key={r}><input type="radio" name="resultado" value={r} required disabled={!fila.resultados_permitidos.includes(r)} />{nombres[r]}</label>)}</div>
        <div className="grupo"><label className="campo">Número de sesión<input name="numero_sesion" maxLength={120} required /></label><label className="campo">Número de acuerdo<input name="acuerdo" maxLength={120} required /></label><label className="campo">Fecha de resolución<input type="date" name="fecha_resolucion" required /></label><label className="campo">Evidencia del acuerdo (PDF)<input type="file" name="archivo" accept="application/pdf,.pdf" required /></label></div><label className="campo">Motivo y fundamento<textarea name="motivo" required /></label><label className="campo">Observaciones adicionales<textarea name="observaciones" /></label><button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 18 }}>{ocupado ? 'Registrando...' : 'Registrar resolución'}</button>
      </form>}</section></> : !error ? <p>Cargando expediente...</p> : null}</Permitido>;
}
