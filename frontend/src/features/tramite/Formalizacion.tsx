import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { abrirArchivo, apiTramite, leerCuenta, PROGRAMAS } from './cliente';
import type { Solicitud } from './Solicitudes';

type Compromiso = { id: number; texto: string; marcado: boolean; documento_id: number | null };
type Anexo = { clave: string; titulo: string; documento_id: number | null };
type Contrato = { formalizado: boolean; documento_id: number; clabe?: string; compromisos: Compromiso[] };
type Verificacion = { clave: string; titulo: string; documento_id: number | null };
type Cierre = { tipo: string; texto: string; archivos: Verificacion[] };
type Expediente = Solicitud & { nombre_solicitante: string; pide_clabe?: boolean; anexos?: Anexo[]; contrato: Contrato | null; verificacion?: Verificacion[]; informe?: { marca: string; correccion?: string; archivos: Verificacion[] }; cierre?: Cierre; entregas?: { id: number; fecha: string; tipo: string; monto: string }[] };
const PAPELES: Record<string, string> = { denominacion: 'Denominación', titular: 'Persona solicitante', secretaria: 'Secretario(a)', tesoreria: 'Tesorero(a)', segunda: 'Segunda persona beneficiaria' };
const PAPELES_NUCLEO: Record<string, string> = { denominacion: 'Denominación del núcleo', titular: 'Presidencia del comisariado', secretaria: 'Secretaría del comisariado', tesoreria: 'Tesorería del comisariado', segunda: 'Segunda persona beneficiaria' };
const ORDEN_NUCLEO = ['denominacion', 'titular', 'secretaria', 'tesoreria', 'segunda'];
const ACTAS_NUCLEO = [
  { clase: 'tenencia', titulo: 'Acreditación de propiedad o posesión' },
  { clase: 'acta_predio', titulo: 'Acta de asamblea de incorporación' },
  { clase: 'acta_eleccion', titulo: 'Acta de elección' },
];
const mensaje = (error: unknown) => error instanceof Error ? error.message : 'No se pudo completar la operación';

function ArchivosAnexo({ fila, onError }: { fila: Expediente; onError: (texto: string) => void }) {
  const piezas = (fila.anexos || []).filter((pieza) => pieza.documento_id);
  if (piezas.length === 0) return null;
  return <div className="compromisos" style={{ marginTop: 12 }}>
    {piezas.map((pieza) => <div key={pieza.clave} className="compromiso">
      <p>{pieza.titulo}</p>
      <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button>
    </div>)}
  </div>;
}

function textoMarca(compromiso: Compromiso) {
  return compromiso.marcado ? 'Marcado' : 'Sin marcar';
}

function Permitido({ puesto, children }: { puesto: string; children: ReactNode }) {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== puesto) return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

function usarLista(ruta: string, puesto: string) {
  const [filas, setFilas] = useState<Expediente[]>([]);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  useEffect(() => {
    if (leerCuenta()?.puesto === puesto) apiTramite<Expediente[]>(ruta).then(setFilas).catch((causa) => setError(mensaje(causa))).finally(() => setCargando(false));
  }, [ruta, puesto]);
  return { filas, error, cargando };
}

function Tabla({ filas, destino }: { filas: Expediente[]; destino: string }) {
  return <div className="tabla" style={{ overflowX: 'auto' }}><table><thead><tr><th>Folio</th><th>Solicitante y predio</th><th>Programa</th><th>Contrato</th><th></th></tr></thead><tbody>
    {filas.map((fila) => <tr key={fila.id}><td>{fila.folio || 'Sin folio'}</td><td>{fila.nombre_solicitante}<br />{fila.nombre_predio || 'Sin predio'}</td><td>{PROGRAMAS[fila.programa] || fila.programa}</td><td>{fila.contrato?.formalizado ? 'Formalizado' : fila.contrato ? 'Sin formalizar' : 'Sin contrato'}</td><td><Link className="btn btn-outline" style={{ margin: '8px 0' }} to={`${destino}/${fila.id}`}>Abrir</Link></td></tr>)}
  </tbody></table>{filas.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay solicitudes en esta sección.</p> : null}</div>;
}

type Pago = {
  id: number;
  folio: string;
  nombre_solicitante: string;
  nombre_predio: string;
  programa: string;
  es_navidad: boolean;
  pide_clabe: boolean;
  banco: string;
  cuenta: string;
  clabe: string;
  piezas: { clave: string; titulo: string; documento_id: number | null }[];
};

export function DatosPagoFinanzas() {
  const [filas, setFilas] = useState<Pago[]>([]);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  useEffect(() => {
    if (leerCuenta()?.puesto === 'administracion_finanzas') apiTramite<Pago[]>('/finanzas/pagos').then(setFilas).catch((causa) => setError(mensaje(causa))).finally(() => setCargando(false));
  }, []);
  return <Permitido puesto="administracion_finanzas">
    <h1>Datos de pago</h1>
    <p className="subtitle">En esta pantalla están el banco, el número de cuenta y la CLABE que quedaron en el expediente con el contrato de adhesión. Con esos datos se entrega el recurso. El contrato lo elabora el área técnica.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {cargando ? <p>Cargando datos de pago...</p> : <div className="tabla" style={{ overflowX: 'auto' }}><table>
      <thead><tr><th>Folio</th><th>Persona y predio</th><th>Programa</th><th>Banco</th><th>Número de cuenta</th><th>CLABE</th><th>Documento</th></tr></thead>
      <tbody>
        {filas.map((fila) => {
          const bancario = fila.piezas.find((pieza) => pieza.clave === 'documento_bancario');
          return <tr key={fila.id}>
            <td>{fila.folio || 'Sin folio'}</td>
            <td>{fila.nombre_solicitante}<br />{fila.nombre_predio || 'Sin predio'}</td>
            <td>{PROGRAMAS[fila.programa] || fila.programa}{fila.es_navidad ? ', navidad' : ''}</td>
            <td>{fila.pide_clabe ? (fila.banco || 'Sin banco') : '—'}</td>
            <td>{fila.pide_clabe ? (fila.cuenta || 'Sin cuenta') : '—'}</td>
            <td>{fila.pide_clabe ? (fila.clabe || 'Sin CLABE') : fila.programa === 'PSA' ? 'Cheque nominativo' : 'Sin entrega en dinero'}</td>
            <td>{bancario?.documento_id ? <button type="button" className="btn btn-outline" style={{ margin: '8px 0' }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${bancario.documento_id}`).catch((causa) => setError(mensaje(causa)))}>Ver documento</button> : <span className="nota">Sin documento</span>}</td>
          </tr>;
        })}
      </tbody>
    </table>{filas.length === 0 ? <p className="nota" style={{ padding: 16 }}>El contrato de adhesión todavía no está en el expediente.</p> : null}</div>}
  </Permitido>;
}

export function BandejaFinanzas() {
  const { filas, error, cargando } = usarLista('/finanzas/solicitudes', 'administracion_finanzas');
  return <Permitido puesto="administracion_finanzas"><h1>Por formalizar</h1><p className="subtitle">En esta pantalla están las personas que el comité marcó como beneficiarias.</p>{error ? <p className="aviso">{error}</p> : cargando ? <p>Cargando contratos...</p> : <Tabla filas={filas} destino="/tramite/finanzas" />}</Permitido>;
}

export function ContratoFinanzas() {
  const { id = '' } = useParams();
  const [fila, setFila] = useState<Expediente | null>(null);
  const [error, setError] = useState('');
  const [renglones, setRenglones] = useState(['']);
  const [formalizado, setFormalizado] = useState('no');
  const [ocupado, setOcupado] = useState(false);
  useEffect(() => {
    apiTramite<Expediente>(`/finanzas/solicitudes/${id}`).then((cargada) => {
      setFila(cargada);
      if (cargada.contrato?.compromisos.length) setRenglones(cargada.contrato.compromisos.map((item) => item.texto));
      if (cargada.contrato?.formalizado) setFormalizado('si');
    }).catch((causa) => setError(mensaje(causa)));
  }, [id]);
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const origen = new FormData(formulario);
    const datos = new FormData();
    datos.set('formalizado', formalizado);
    datos.set('clabe', String(origen.get('clabe') || ''));
    renglones.map((texto) => texto.trim()).filter(Boolean).forEach((texto) => datos.append('compromisos', texto));
    for (const clave of ['archivo', ...(fila?.anexos || []).map((pieza) => pieza.clave)]) {
      const archivo = origen.get(clave);
      if (archivo instanceof File && archivo.size) datos.append(clave, archivo);
    }
    setOcupado(true);
    try {
      setFila(await apiTramite<Expediente>(`/finanzas/solicitudes/${id}/contrato`, { method: 'POST', body: datos }));
      setError('');
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  if (!fila && !error) return <Permitido puesto="administracion_finanzas"><p>Cargando contrato...</p></Permitido>;
  return <Permitido puesto="administracion_finanzas">
    <Link className="btn btn-outline" to="/tramite/finanzas">Volver</Link>
    <h1>{fila?.nombre_solicitante || 'Contrato'}</h1>
    <p className="subtitle">En esta pantalla se guarda el contrato ya firmado, los compromisos, la CLABE cuando el programa la pide y el archivo de metas.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {fila ? <section className="bloque"><p className="nota">{fila.nombre_predio || 'Sin predio'} · {PROGRAMAS[fila.programa] || fila.programa} · {fila.folio || 'Sin folio'}. La firma ya se hizo en persona.</p>
      {fila.contrato?.documento_id ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${fila.contrato?.documento_id}`).catch((causa) => setError(mensaje(causa)))}>Contrato firmado</button> : null}
      {fila.contrato?.formalizado ? <div style={{ marginTop: 12 }}>
        {fila.contrato.clabe ? <p>CLABE {fila.contrato.clabe}</p> : fila.pide_clabe ? null : <p className="nota">{fila.programa === 'PSA' ? 'PSAHEM se paga con cheque nominativo. No pide CLABE.' : 'El concepto de Navidad no pide CLABE ni una entrega en dinero.'}</p>}
        {fila.contrato.compromisos.map((item) => <p key={item.id} className="nota">{item.texto}</p>)}
        <ArchivosAnexo fila={fila} onError={setError} />
      </div> : <form onSubmit={guardar}>
        <label className="campo" style={{ marginTop: 12 }}>Contrato firmado<input type="file" name="archivo" accept="application/pdf,.pdf" /></label>
        {fila.pide_clabe ? <label className="campo" style={{ marginTop: 12 }}>CLABE<input name="clabe" inputMode="numeric" maxLength={18} defaultValue={fila.contrato?.clabe || ''} /></label> : <p className="nota" style={{ marginTop: 12 }}>{fila.programa === 'PSA' ? 'PSAHEM se paga con cheque nominativo. No pide CLABE.' : 'El concepto de Navidad no pide CLABE ni una entrega en dinero.'}</p>}
        {(fila.anexos || []).map((pieza) => <label key={pieza.clave} className="campo" style={{ marginTop: 12 }}>{pieza.titulo}{pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => setError(mensaje(causa)))}>Ver archivo</button> : null}<input type="file" name={pieza.clave} accept="application/pdf,.pdf" /></label>)}
        <h2 style={{ marginTop: 18 }}>Compromisos</h2>
        {renglones.map((texto, indice) => <label key={indice} className="campo">Renglón {indice + 1}<input value={texto} onChange={(evento) => setRenglones(renglones.map((actual, posicion) => posicion === indice ? evento.target.value : actual))} /></label>)}
        <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => setRenglones([...renglones, ''])}>Agregar renglón</button>
        <label className="campo" style={{ marginTop: 12 }}>Formalización<select value={formalizado} onChange={(evento) => setFormalizado(evento.target.value)}><option value="no">Sin formalizar</option><option value="si">Formalizado</option></select></label>
        <p className="nota" style={{ marginTop: 12 }}>El archivo es la versión firmada por la persona y por PROBOSQUE. Cada renglón queda para que seguimiento marque el avance. La marca no cierra el apoyo.</p>
        <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 18 }}>{ocupado ? 'Guardando...' : 'Guardar contrato'}</button>
      </form>}
    </section> : null}
  </Permitido>;
}

export { BandejaSeguimiento, ExpedienteSeguimiento } from './Seguimiento';
