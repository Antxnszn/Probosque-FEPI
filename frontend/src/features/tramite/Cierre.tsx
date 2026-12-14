import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { PROGRAMAS, abrirArchivo, apiTramite, leerCuenta } from './cliente';

type ArchivoPieza = { clave: string; titulo: string; documento_id: number | null; nota?: string };
type Hecho = { etiqueta: string; valor: string };
type ArchivoFila = {
  id: number;
  nombre_solicitante: string;
  nombre_predio: string;
  programa: string;
  delegacion: string;
  folio: string;
  resultado: string;
  resumen: string;
  linea: string;
  fecha: string;
  pasado: boolean;
  hechos: Hecho[];
  cierre: { tipo: string; texto: string; archivos: ArchivoPieza[] };
};

function fechaCorta(valor: string) {
  return valor.replace(/(\d{4})-(\d{2})-(\d{2})/g, '$3/$2/$1');
}

function nombreResultado(resultado: string) {
  if (resultado === 'reintegro') return 'Reintegro';
  if (resultado === 'cierre') return 'Cierre';
  return resultado;
}

type Indicador = {
  programa: string;
  beneficiario: number;
  lista_espera: number;
  fuera: number;
  disponibles: { nombre: string; valor: string }[];
  padron: { nombre: string; folio: string; predio: string; municipio: string; hectareas: string; monto: string }[];
};

type Queja = { id: number; nombre: string; programa: string; nombre_predio: string; texto: string; respuesta: string };

function Guardia({ puestos, children }: { puestos: string[]; children: ReactNode }) {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || !puestos.includes(cuenta.puesto || '')) return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

function Descargas({ fila, onError }: { fila: ArchivoFila; onError: (mensaje: string) => void }) {
  return <div className="compromisos" style={{ marginTop: 12 }}>
    {(fila.cierre?.archivos || []).filter((pieza) => pieza.documento_id).map((pieza) => <div key={pieza.clave} className="compromiso">
      <p>{pieza.titulo}{pieza.nota ? <><br /><span className="nota">{pieza.nota}</span></> : null}</p>
      <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(causa instanceof Error ? causa.message : 'No se pudo descargar el archivo'))}>Descargar</button>
    </div>)}
  </div>;
}

export function BandejaArchivoSeguimiento() {
  const [filas, setFilas] = useState<ArchivoFila[]>([]);
  const [error, setError] = useState('');
  useEffect(() => {
    apiTramite<ArchivoFila[]>('/seguimiento/archivo').then(setFilas).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudieron consultar los expedientes'));
  }, []);
  return <Guardia puestos={['seguimiento']}>
    <h1>Listos para archivo</h1>
    <p className="subtitle">En esta pantalla están los apoyos cuyo seguimiento ya terminó. El resultado sale de lo que ya quedó en el expediente. Gestión documental recibe los tres archivos cuando el pase queda registrado.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {filas.length === 0 ? <p className="nota">Todavía no hay un apoyo listo para el pase.</p> : <section className="tabla"><table>
      <thead><tr><th>Persona y predio</th><th>Folio</th><th>Resultado</th><th>Lo que ya está</th><th></th></tr></thead>
      <tbody>
        {filas.map((fila) => <tr key={fila.id}>
          <td>{fila.nombre_solicitante}<br />{fila.nombre_predio || 'Sin predio'}</td>
          <td>{fila.folio || '—'}</td>
          <td><span className={fila.resultado === 'reintegro' ? 'estado espera' : 'estado'}>{nombreResultado(fila.resultado)}</span></td>
          <td>{fila.resumen}</td>
          <td><Link className="btn btn-outline" to={`/tramite/seguimiento/archivo/${fila.id}`}>Abrir</Link></td>
        </tr>)}
      </tbody>
    </table></section>}
    <p className="nota" style={{ marginTop: 12 }}>La persona beneficiaria ya no interviene. Un apoyo sin las ministraciones avisadas, o sin el depósito del reintegro, no aparece en esta lista.</p>
  </Guardia>;
}

export function ExpedienteArchivoSeguimiento() {
  const { id } = useParams();
  const [fila, setFila] = useState<ArchivoFila | null>(null);
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  useEffect(() => {
    apiTramite<ArchivoFila>(`/seguimiento/archivo/${id}`).then(setFila).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudo consultar el expediente'));
  }, [id]);
  async function pasar(evento: FormEvent) {
    evento.preventDefault();
    setOcupado(true);
    setError('');
    try {
      setFila(await apiTramite<ArchivoFila>(`/seguimiento/archivo/${id}`, { method: 'POST' }));
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo registrar el pase');
    } finally {
      setOcupado(false);
    }
  }
  const reintegro = fila?.resultado === 'reintegro';
  return <Guardia puestos={['seguimiento']}>
    <Link className="btn btn-outline" to="/tramite/seguimiento/archivo">Volver</Link>
    <h1>{fila ? `${fila.nombre_solicitante} · ${fila.folio || 'Sin folio'}` : 'Expediente'}</h1>
    <p className="subtitle">{reintegro
      ? 'En esta pantalla se pasa el expediente a gestión documental. El resultado es reintegro porque el depósito de lo ya ministrado ya está registrado.'
      : 'En esta pantalla se pasa el expediente a gestión documental. El resultado es cierre porque el paquete está completo y las ministraciones ya tienen aviso.'}</p>
    {error ? <p className="aviso">{error}</p> : null}
    {fila ? <>
      <section className="bloque"><p className="nota">{fila.linea}</p></section>
      <section className="bloque">
        <h2>Lo que ya está en el expediente</h2>
        <div className="opciones" style={{ marginTop: 12 }}>
          {fila.hechos.map((hecho) => <p className="compromiso" key={hecho.etiqueta}>{hecho.etiqueta} <span className={hecho.valor === 'No se pidió' ? 'estado vacio' : 'estado'}>{fechaCorta(hecho.valor)}</span></p>)}
        </div>
      </section>
      <section className="bloque">
        <h2>Resultado</h2>
        <p className="nota" style={{ marginTop: 12 }}>{reintegro
          ? 'Reintegro. Queda fijo con el depósito ya registrado. El pase no vuelve a pedir el dinero ni abre la segunda ministración.'
          : 'Cierre. Queda fijo con lo ya registrado. En esta pantalla no se vuelve a elegir entre cierre y reintegro.'}</p>
      </section>
      <section className="bloque">
        <h2>Pase</h2>
        {fila.pasado
          ? <p className="nota" style={{ marginTop: 12 }}>El expediente quedó en gestión documental{fila.fecha ? ` el ${fechaCorta(fila.fecha)}` : ''}.</p>
          : <form onSubmit={pasar}>
            <p className="nota" style={{ marginTop: 12 }}>{reintegro
              ? 'Al registrarse se arman el expediente de pagos, el del predio y el administrativo. El de pagos incluye el reintegro depositado. Gestión documental y UIPPE los consultan.'
              : 'Al registrarse se arman el expediente de pagos, el del predio y el administrativo. Gestión documental y UIPPE los consultan. El apoyo deja de estar en seguimiento.'}</p>
            <button className="btn btn-primary" type="submit" style={{ marginTop: 16 }} disabled={ocupado}>Pasar a gestión documental</button>
          </form>}
      </section>
    </> : null}
  </Guardia>;
}

export function BandejaArchivo() {
  const [filas, setFilas] = useState<ArchivoFila[]>([]);
  const [error, setError] = useState('');
  useEffect(() => {
    apiTramite<ArchivoFila[]>('/archivo/solicitudes').then(setFilas).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudieron consultar los expedientes'));
  }, []);
  return <Guardia puestos={['gestion_documental', 'uippe']}>
    <h1>Expedientes recibidos</h1>
    <p className="subtitle">En esta pantalla se consultan los expedientes que seguimiento ya pasó. Cada uno trae tres archivos. UIPPE ve las mismas descargas.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {filas.length === 0 ? <p className="nota">Un apoyo que sigue en seguimiento no aparece.</p> : <section className="tabla"><table>
      <thead><tr><th>Persona y predio</th><th>Folio</th><th>Programa</th><th>Resultado</th><th>Pase</th><th></th></tr></thead>
      <tbody>
        {filas.map((fila) => <tr key={fila.id}>
          <td>{fila.nombre_solicitante}<br />{fila.nombre_predio || 'Sin predio'}</td>
          <td>{fila.folio || '—'}</td>
          <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
          <td><span className={fila.resultado === 'reintegro' ? 'estado espera' : 'estado'}>{nombreResultado(fila.resultado)}</span></td>
          <td>{fila.fecha ? fechaCorta(fila.fecha) : '—'}</td>
          <td><Link className="btn btn-outline" to={`/tramite/archivo/${fila.id}`}>Abrir</Link></td>
        </tr>)}
      </tbody>
    </table></section>}
    <p className="nota" style={{ marginTop: 12 }}>El resultado no se cambia aquí. Los tres archivos no se arman a mano. Un apoyo que sigue en seguimiento no aparece.</p>
  </Guardia>;
}

export function ExpedienteArchivo() {
  const { id } = useParams();
  const [fila, setFila] = useState<ArchivoFila | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    apiTramite<ArchivoFila>(`/archivo/solicitudes/${id}`).then(setFila).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudo consultar el expediente'));
  }, [id]);
  const reintegro = fila?.resultado === 'reintegro';
  return <Guardia puestos={['gestion_documental', 'uippe']}>
    <Link className="btn btn-outline" to="/tramite/archivo">Volver</Link>
    <h1>{fila ? `${fila.nombre_solicitante} · ${fila.folio || 'Sin folio'}` : 'Expediente'}</h1>
    <p className="subtitle">{reintegro
      ? 'En esta pantalla se consultan los tres expedientes que se armaron al pasar el apoyo. El resultado es reintegro.'
      : 'En esta pantalla se consultan los tres expedientes que se armaron al pasar el apoyo. El resultado es cierre.'}</p>
    {error ? <p className="aviso">{error}</p> : null}
    {fila ? <>
      <section className="bloque"><p className="nota">{fila.linea}{fila.fecha ? ` · Pase del ${fechaCorta(fila.fecha)}` : ''}</p></section>
      <section className="bloque">
        <h2>Archivos</h2>
        <Descargas fila={fila} onError={setError} />
        <p className="nota" style={{ marginTop: 12 }}>{reintegro
          ? 'UIPPE consulta estos mismos tres archivos. La sanción y el listado de personas incumplidas no se registran en esta pantalla.'
          : 'UIPPE consulta estos mismos tres archivos. Desde aquí no se reabre el seguimiento ni se registra otro pago.'}</p>
      </section>
    </> : null}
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
    <p className="subtitle">En esta pantalla se consultan los conteos de la resolución y las cifras que ya se pueden sumar del expediente de cada persona beneficiaria.</p>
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
    <section className="bloque">
      <h2>Cifras que ya están en el expediente</h2>
      <table>
        <thead><tr><th>Programa</th><th>Indicador</th><th>Valor</th></tr></thead>
        <tbody>
          {filas.flatMap((fila) => (fila.disponibles || []).map((dato) => <tr key={`${fila.programa}-${dato.nombre}`}>
            <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
            <td>{dato.nombre}</td>
            <td>{dato.valor}</td>
          </tr>))}
        </tbody>
      </table>
      <p className="nota" style={{ marginTop: 12 }}>La superficie es la factible del dictamen, o la comprobada en la visita, o la del polígono. El monto es la suma de las ministraciones avisadas. Las toneladas usan la ecuación alométrica del módulo de carbono con la última lectura de cada predio. El volumen, en metros cúbicos, es la superficie de cuenca alta por 10 por la lámina en milímetros: la lluvia baja según la pendiente y no pasa de la infiltración del suelo en una hora. Las plantas, las obras y las plantas por especie son el conteo de la última visita. Los empleos no tienen dato.</p>
    </section>
    <section className="bloque">
      <h2>Padrón</h2>
      {filas.every((fila) => (fila.padron || []).length === 0) ? <p className="nota">Todavía no hay personas beneficiarias.</p> : <table>
        <thead><tr><th>Programa</th><th>Persona</th><th>Folio</th><th>Predio</th><th>Municipio</th><th>Superficie</th><th>Monto avisado</th></tr></thead>
        <tbody>
          {filas.flatMap((fila) => (fila.padron || []).map((persona) => <tr key={`${fila.programa}-${persona.folio}-${persona.nombre}`}>
            <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
            <td>{persona.nombre}</td>
            <td>{persona.folio || '—'}</td>
            <td>{persona.predio || '—'}</td>
            <td>{persona.municipio || '—'}</td>
            <td>{persona.hectareas}</td>
            <td>{persona.monto}</td>
          </tr>))}
        </tbody>
      </table>}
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
