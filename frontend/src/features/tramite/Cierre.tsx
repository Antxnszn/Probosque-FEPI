import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Navigate } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { PROGRAMAS, abrirArchivo, apiTramite, leerCuenta } from './cliente';

type CierreFila = {
  id: number;
  nombre_solicitante: string;
  programa: string;
  nombre_predio: string;
  folio: string;
  cierre: { tipo: string; texto: string; archivos: { clave: string; titulo: string; documento_id: number | null }[] };
};

type Indicador = { programa: string; beneficiario: number; lista_espera: number; fuera: number };

type Queja = { id: number; nombre: string; programa: string; nombre_predio: string; texto: string; respuesta: string };

function Guardia({ puestos, children }: { puestos: string[]; children: ReactNode }) {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || !puestos.includes(cuenta.puesto || '')) return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

export function BandejaArchivo() {
  const [filas, setFilas] = useState<CierreFila[]>([]);
  const [error, setError] = useState('');
  useEffect(() => {
    apiTramite<CierreFila[]>('/archivo/solicitudes').then(setFilas).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudieron consultar los expedientes'));
  }, []);
  return <Guardia puestos={['gestion_documental', 'uippe']}>
    <h1>Expedientes del cierre</h1>
    <p className="subtitle">En esta pantalla se descargan los expedientes de pagos, del predio y administrativo de las solicitudes cerradas.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {filas.length === 0 ? <p className="nota">Las descargas aparecen cuando la solicitud ya tiene cierre.</p> : filas.map((fila) => <section className="bloque" key={fila.id}>
      <h2>{fila.nombre_solicitante}</h2>
      <p>{fila.nombre_predio || 'Solicitud'}. {PROGRAMAS[fila.programa] || fila.programa}. Folio {fila.folio || '—'}.</p>
      <div className="compromisos" style={{ marginTop: 12 }}>
        {(fila.cierre?.archivos || []).filter((pieza) => pieza.documento_id).map((pieza) => <div key={pieza.clave} className="compromiso">
          <p>{pieza.titulo}</p>
          <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudo descargar el archivo'))}>Descargar</button>
        </div>)}
      </div>
    </section>)}
  </Guardia>;
}

export function Indicadores() {
  const [filas, setFilas] = useState<Indicador[]>([]);
  const [error, setError] = useState('');
  useEffect(() => {
    apiTramite<Indicador[]>('/indicadores').then(setFilas).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudieron consultar los indicadores'));
  }, []);
  return <Guardia puestos={['uippe']}>
    <h1>Indicadores del ejercicio</h1>
    <p className="subtitle">En esta pantalla se consultan, por programa, los conteos de beneficiario, lista de espera y fuera del programa.</p>
    {error ? <p className="aviso">{error}</p> : null}
    <section className="bloque">
      <table>
        <thead><tr><th>Programa</th><th>Beneficiario</th><th>Lista de espera</th><th>Fuera del programa</th></tr></thead>
        <tbody>
          {filas.map((fila) => <tr key={fila.programa}>
            <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
            <td>{fila.beneficiario}</td>
            <td>{fila.lista_espera}</td>
            <td>{fila.fuera}</td>
          </tr>)}
        </tbody>
      </table>
    </section>
  </Guardia>;
}

export function BandejaQuejas() {
  const [filas, setFilas] = useState<Queja[]>([]);
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(0);
  useEffect(() => {
    apiTramite<Queja[]>('/quejas').then(setFilas).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudieron consultar las quejas'));
  }, []);
  async function responder(evento: FormEvent<HTMLFormElement>, queja: Queja) {
    evento.preventDefault();
    const datos = new FormData(evento.currentTarget);
    const respuesta = String(datos.get('respuesta') || '').trim();
    if (!respuesta) {
      setError('La respuesta necesita un texto');
      return;
    }
    const cuerpo = new FormData();
    cuerpo.set('respuesta', respuesta);
    setOcupado(queja.id);
    try {
      const actual = await apiTramite<Queja>(`/quejas/${queja.id}/respuesta`, { method: 'POST', body: cuerpo });
      setFilas((lista) => lista.map((item) => item.id === actual.id ? actual : item));
      setError('');
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo guardar la respuesta');
    } finally {
      setOcupado(0);
    }
  }
  return <Guardia puestos={['organo_control']}>
    <h1>Quejas</h1>
    <p className="subtitle">En esta pantalla se lee la queja de la persona beneficiaria y se guarda la respuesta.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {filas.length === 0 ? <p className="nota">Las quejas aparecen cuando una persona beneficiaria las presenta.</p> : filas.map((fila) => <section className="bloque" key={fila.id}>
      <h2>{fila.nombre}</h2>
      <p>{PROGRAMAS[fila.programa] || fila.programa}. {fila.nombre_predio || 'Solicitud'}.</p>
      <p>{fila.texto}</p>
      {fila.respuesta ? <div className="correccion-detalle" style={{ marginTop: 12 }}><p className="correccion-etiqueta">Respuesta</p><p>{fila.respuesta}</p></div> : <form onSubmit={(evento) => responder(evento, fila)}>
        <label className="campo" style={{ marginTop: 12 }}>Respuesta<textarea name="respuesta" maxLength={1000} /></label>
        <button className="btn btn-primary" disabled={ocupado === fila.id} style={{ marginTop: 12 }}>{ocupado === fila.id ? 'Guardando...' : 'Guardar respuesta'}</button>
      </form>}
    </section>)}
  </Guardia>;
}
