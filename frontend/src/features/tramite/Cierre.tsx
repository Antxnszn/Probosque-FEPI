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

const ORDEN_INDICADORES = ['CC', 'PSA', 'RHF', 'PS', 'MFS'] as const;
const CORTO_INDICADOR: Record<string, string> = {
  CC: 'Carbono',
  PSA: 'PSAHEM',
  RHF: 'Restauración',
  PS: 'Plantaciones',
  MFS: 'Manejo',
};

const SUPERFICIE = 'Suma, entre las personas beneficiarias, de la primera superficie mayor que cero: la factible del dictamen, la comprobada en la visita o la del polígono.';
const MONTO = 'Suma de las ministraciones con estado avisado.';
const PERSONAS = 'Conteo de personas con resolución aprobada.';

const CALCULO: Record<string, string> = {
  'Hectáreas conservadas': SUPERFICIE,
  'Toneladas de bióxido de carbono': 'Ecuación alométrica de la última visita: biomasa del árbol según diámetro, altura y densidad, por la superficie, la fracción de carbono y 3.6667. Una especie sin ecuación se guarda y no entra.',
  'Montos avisados': MONTO,
  'Personas en el padrón': PERSONAS,
  'Hectáreas con recarga protegida': SUPERFICIE,
  'Volumen potencial infiltrado': 'Hectáreas de cuenca alta por 10 por la lámina de la última visita. La lámina es la lluvia reducida por la pendiente y no pasa de la infiltración del suelo en una hora.',
  'Inversión ejercida': MONTO,
  'Hectáreas restauradas': SUPERFICIE,
  'Plantas vistas': 'Suma del conteo de plantas de la última visita.',
  'Obras de suelo vistas': 'Suma del conteo de obras de suelo de la última visita.',
  'Personas beneficiarias': PERSONAS,
  'Superficie reconvertida': SUPERFICIE,
  'Especies vistas': 'Especies del inventario de la última visita. Si no hay inventario, queda el texto de especies de la visita inicial.',
  'Superficie bajo manejo': SUPERFICIE,
  'Estudios aprobados': 'Solicitudes beneficiarias que marcaron estudio técnico forestal.',
  'Con cadena de custodia': 'Solicitudes beneficiarias que marcaron cadena de custodia o su mantenimiento.',
};

type Ejercicio = {
  convocatoria_id: number;
  titulo: string;
  programa: string;
  estado: string;
  lectura: string;
  aprobadas: number;
  archivadas: number;
  en_tramite: number;
  puede_cerrar: boolean;
};

export function Indicadores() {
  const [filas, setFilas] = useState<Indicador[]>([]);
  const [ejercicios, setEjercicios] = useState<Ejercicio[]>([]);
  const [programa, setPrograma] = useState('CC');
  const [pasada, setPasada] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState('');

  function cargar(convocatoriaId: number | null) {
    const ruta = convocatoriaId === null ? '/indicadores' : `/indicadores?convocatoria_id=${convocatoriaId}`;
    return Promise.all([
      apiTramite<Indicador[]>(ruta),
      apiTramite<Ejercicio[]>('/ejercicios'),
    ]).then(([tableros, lista]) => {
      setFilas(tableros);
      setEjercicios(lista);
    });
  }

  useEffect(() => {
    cargar(pasada).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudieron consultar los indicadores'));
  }, [pasada]);

  async function llevar(convocatoriaId: number) {
    setOcupado(`llevar-${convocatoriaId}`);
    setError('');
    try {
      const resultado = await apiTramite<{ pasadas: number; omitidas: { motivo: string }[] }>(`/indicadores/llevar?convocatoria_id=${convocatoriaId}`, { method: 'POST' });
      await cargar(pasada);
      if (resultado.omitidas.length > 0) {
        const motivos = [...new Set(resultado.omitidas.map((item) => item.motivo))];
        setError(`${resultado.omitidas.length} apoyos de esta convocatoria no se pasaron. ${motivos.join(' ')}`);
      }
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudieron llevar los apoyos');
    } finally {
      setOcupado('');
    }
  }

  async function cerrar(ejercicio: Ejercicio) {
    setOcupado(`cerrar-${ejercicio.convocatoria_id}`);
    setError('');
    try {
      await apiTramite(`/convocatorias/${ejercicio.convocatoria_id}/cerrar`, { method: 'POST' });
      setPasada(null);
      await cargar(null);
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo cerrar el ejercicio');
    } finally {
      setOcupado('');
    }
  }

  const actual = filas.find((fila) => fila.programa === programa);
  const abiertas = ejercicios.filter((fila) => fila.estado !== 'historica');
  const pasadas = ejercicios.filter((fila) => fila.estado === 'historica');
  const vista = pasadas.find((fila) => fila.convocatoria_id === pasada);
  const padron = actual?.padron || [];
  return <Guardia puestos={['uippe']}>
    <h1>Indicadores del ejercicio</h1>
    <p className="subtitle">En esta pantalla cada programa abre sus conteos, las cifras del expediente y el padrón de personas beneficiarias. El padrón de una convocatoria cerrada no se suma con el de la siguiente.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {vista ? <section className="bloque">
      <h2>Ejercicio cerrado</h2>
      <p>{vista.titulo}. Estas personas se quedan en esta convocatoria.</p>
      <button className="btn btn-outline" type="button" onClick={() => setPasada(null)}>Volver al ejercicio abierto</button>
    </section> : <section className="bloque">
      <h2>Apoyos que todavía no están aquí</h2>
      <p>Cada convocatoria tiene su botón. Completa solo a quien ya es persona beneficiaria de esa convocatoria y aún no tiene pase: registra la visita de cumplimiento con las cifras que el expediente ya guardó, el paquete del programa y los avisos de pago por el monto de la lista. Quien sigue en trámite o quedó fuera no entra.</p>
      <h2 style={{ marginTop: 20 }}>Cierre del ejercicio</h2>
      <p>Se habilita por convocatoria cuando cada persona beneficiaria ya tiene cierre y está en archivo. Al cerrarlo, la convocatoria deja de estar vigente y pasa a convocatorias pasadas. Después se puede crear otra del mismo programa, con otras personas y otra lista.</p>
      {abiertas.length === 0 ? <p className="nota">No hay una convocatoria abierta.</p> : <table>
        <thead><tr><th>Convocatoria</th><th>Programa</th><th>En archivo</th><th></th></tr></thead>
        <tbody>
          {abiertas.map((fila) => <tr key={fila.convocatoria_id}>
            <td>{fila.titulo}</td>
            <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
            <td>{fila.archivadas} de {fila.aprobadas}{fila.en_tramite > 0 ? `. ${fila.en_tramite} siguen en trámite y se quedan en esta convocatoria.` : ''}</td>
            <td className="acciones">
              <button className="btn btn-outline" type="button" disabled={fila.aprobadas === 0 || fila.archivadas === fila.aprobadas || ocupado !== ''} onClick={() => llevar(fila.convocatoria_id)}>{ocupado === `llevar-${fila.convocatoria_id}` ? 'Llevando...' : 'Llevar pendientes'}</button>
              <button className="btn btn-primary" type="button" disabled={!fila.puede_cerrar || ocupado !== ''} onClick={() => cerrar(fila)}>{ocupado === `cerrar-${fila.convocatoria_id}` ? 'Cerrando...' : 'Cerrar ejercicio'}</button>
            </td>
          </tr>)}
        </tbody>
      </table>}
      {pasadas.length === 0 ? null : <>
        <h2 style={{ marginTop: 20 }}>Convocatorias pasadas</h2>
        <table>
          <thead><tr><th>Convocatoria</th><th>Programa</th><th>En archivo</th><th></th></tr></thead>
          <tbody>
            {pasadas.map((fila) => <tr key={fila.convocatoria_id}>
              <td>{fila.titulo}</td>
              <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
              <td>{fila.archivadas} de {fila.aprobadas}</td>
              <td><button className="btn btn-outline" type="button" onClick={() => { setPrograma(fila.programa); setPasada(fila.convocatoria_id); }}>Ver indicadores</button></td>
            </tr>)}
          </tbody>
        </table>
      </>}
    </section>}
    <div className="technical-tabs" role="tablist" aria-label="Programas">
      {(vista ? ORDEN_INDICADORES.filter((clave) => clave === vista.programa) : ORDEN_INDICADORES).map((clave) => {
        const fila = filas.find((item) => item.programa === clave);
        return (
          <button key={clave} type="button" role="tab" aria-selected={programa === clave} className={programa === clave ? 'technical-tab selected' : 'technical-tab'} onClick={() => setPrograma(clave)}>
            <strong>{CORTO_INDICADOR[clave]}</strong>
            <small>{fila ? `${fila.beneficiario} beneficiarios` : 'Sin conteo'}</small>
          </button>
        );
      })}
    </div>
    <section className="bloque">
      <h2>{PROGRAMAS[programa] || programa}</h2>
      <table>
        <thead><tr><th>Beneficiario</th><th>Lista de espera</th><th>Fuera del programa</th></tr></thead>
        <tbody>
          <tr>
            <td>{actual?.beneficiario ?? 0}</td>
            <td>{actual?.lista_espera ?? 0}</td>
            <td>{actual?.fuera ?? 0}</td>
          </tr>
        </tbody>
      </table>
    </section>
    <section className="bloque">
      <h2>Cifras que ya están en el expediente</h2>
      <table>
        <thead><tr><th>Indicador</th><th>Valor</th><th>Cálculo</th></tr></thead>
        <tbody>
          {(actual?.disponibles || []).map((dato) => <tr key={dato.nombre}>
            <td>{dato.nombre}</td>
            <td>{dato.valor}</td>
            <td className="calculo">{dato.nombre === 'Plantas vistas' && programa === 'PS' ? 'Suma de plantas por especie en el inventario de la última visita.' : (CALCULO[dato.nombre] || 'El expediente no publica la fórmula de esta cifra.')}</td>
          </tr>)}
        </tbody>
      </table>
      <p className="nota" style={{ marginTop: 12 }}>Los empleos no tienen dato en el expediente.</p>
    </section>
    <section className="bloque">
      <h2>Padrón</h2>
      {padron.length === 0 ? <p className="nota">Todavía no hay personas beneficiarias en este programa.</p> : <table>
        <thead><tr><th>Persona</th><th>Folio</th><th>Predio</th><th>Municipio</th><th>Superficie</th><th>Monto avisado</th></tr></thead>
        <tbody>
          {padron.map((persona) => <tr key={`${persona.folio}-${persona.nombre}`}>
            <td>{persona.nombre}</td>
            <td>{persona.folio || '—'}</td>
            <td>{persona.predio || '—'}</td>
            <td>{persona.municipio || '—'}</td>
            <td>{persona.hectareas}</td>
            <td>{persona.monto}</td>
          </tr>)}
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
