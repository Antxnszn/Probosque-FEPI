import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { TablaEspecies, esEntero, filasEspecie, inventarioLimpio, textoMedicion, type FilaEspecie, type MedicionGuardada } from './especiesVisita';
import { PROGRAMAS, abrirArchivo, apiTramite, leerCuenta } from './cliente';

export type Pieza = { clave: string; titulo: string; documento_id: number | null };
export type Visita = { id: number; fecha: string; documento_id: number; cierre: boolean; resultado?: string; superficie_acreditada?: number | null; medicion?: MedicionGuardada };
export type Reintegro = {
  titulo: string;
  superficie_acreditada: number | null;
  superficie_asignada: number | null;
  porcentaje: string;
  monto: string;
  acuerdo: string;
  fecha_acuerdo: string;
  banco: string;
  clabe: string;
  aviso: string;
  deposito: string;
  estado: string;
};
export type Periodo = {
  abierto: boolean;
  aviso: string;
  pide_aviso: boolean;
  marca_visita: boolean;
  navidad: boolean;
  visitas: Visita[];
  archivos_persona: Pieza[];
  archivos_delegacion: Pieza[];
  paquete: boolean;
  marca: string;
  reintegro?: Reintegro | null;
};

type Resumen = {
  id: number;
  folio: string;
  nombre_solicitante: string;
  nombre_predio: string;
  programa: string;
  visitas: number;
  marca: string;
  paquete: boolean;
  reintegro?: boolean;
  navidad: boolean;
  estado: string;
};

type Expediente = {
  id: number;
  folio?: string;
  programa: string;
  nombre_solicitante?: string;
  nombre_predio?: string;
  superficie_ha?: string | number | null;
  periodo?: Periodo;
};

const mensaje = (error: unknown) => error instanceof Error ? error.message : 'No se pudo completar la operación';

function fechaCorta(valor: string) {
  const [anio, mes, dia] = valor.slice(0, 10).split('-');
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : valor;
}

function pesos(valor: string) {
  const numero = Number(valor);
  if (!Number.isFinite(numero)) return valor;
  return numero.toLocaleString('es-MX', { style: 'currency', currency: 'MXN' });
}

function Permitido({ puesto, children }: { puesto: string; children: ReactNode }) {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== puesto) return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

function textoVisitas(cantidad: number) {
  if (cantidad === 0) return 'Sin minutas';
  return cantidad === 1 ? '1 minuta' : `${cantidad} minutas`;
}

function textoPaquete(fila: Resumen) {
  if (fila.reintegro) return 'En reintegro';
  if (fila.marca === 'completo') return 'Completo';
  if (fila.paquete) return 'Listo para la marca';
  return 'Falta el cierre';
}

export function BandejaPeriodo() {
  const [filas, setFilas] = useState<Resumen[]>([]);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  useEffect(() => {
    if (leerCuenta()?.puesto === 'delegacion') apiTramite<Resumen[]>('/delegacion/seguimiento').then(setFilas).catch((causa) => setError(mensaje(causa))).finally(() => setCargando(false));
  }, []);
  return <Permitido puesto="delegacion">
    <h1>Seguimiento de los apoyos</h1>
    <p className="subtitle">En esta pantalla están las personas beneficiarias de esta delegación cuyo contrato de adhesión ya está en el expediente. Cada visita realizada agrega su minuta. El cierre es otro paso.</p>
    {error ? <p className="aviso">{error}</p> : cargando ? <p>Cargando expedientes...</p> : <div className="tabla" style={{ overflowX: 'auto' }}><table>
      <thead><tr><th>Folio</th><th>Persona y predio</th><th>Programa</th><th>Visitas</th><th>Cierre</th><th></th></tr></thead>
      <tbody>{filas.map((fila) => <tr key={fila.id}>
        <td>{fila.folio || 'Sin folio'}</td>
        <td>{fila.nombre_solicitante}<br />{fila.nombre_predio || 'Sin predio'}</td>
        <td>{PROGRAMAS[fila.programa] || fila.programa}{fila.navidad ? ' · navidad' : ''}</td>
        <td>{textoVisitas(fila.visitas)}</td>
        <td><span className={fila.marca === 'completo' ? 'estado' : 'estado espera'}>{textoPaquete(fila)}</span></td>
        <td><Link className="btn btn-outline" to={`/tramite/periodo/${fila.id}`}>Abrir</Link></td>
      </tr>)}</tbody>
    </table>{filas.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay contratos de adhesión en seguimiento en esta delegación.</p> : null}</div>}
  </Permitido>;
}

export function ExpedientePeriodo() {
  const { id = '' } = useParams();
  const [fila, setFila] = useState<Expediente | null>(null);
  const [error, setError] = useState('');
  const [marca, setMarca] = useState('');
  async function cargar() {
    const actual = await apiTramite<Expediente>(`/delegacion/seguimiento/${id}`);
    setFila(actual);
    const marcada = actual.periodo?.visitas.find((visita) => visita.cierre);
    setMarca(marcada ? String(marcada.id) : '');
  }
  useEffect(() => { cargar().catch((causa) => setError(mensaje(causa))); }, [id]);
  if (!fila && !error) return <Permitido puesto="delegacion"><p>Cargando expediente...</p></Permitido>;
  const periodo = fila?.periodo;
  return <Permitido puesto="delegacion">
    <Link className="btn btn-outline" to="/tramite/periodo">Volver</Link>
    <h1>{fila?.nombre_solicitante || 'Expediente'}{fila?.folio ? ` · ${fila.folio}` : ''}</h1>
    <p className="subtitle">En esta pantalla se acumulan las visitas de este periodo. Cada visita realizada agrega su minuta. El cierre queda aparte, según el programa.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {fila && periodo ? <>
      <section className="bloque"><p className="nota">{fila.nombre_predio || 'Sin predio'} · {PROGRAMAS[fila.programa] || fila.programa}{periodo.navidad ? ' · El mantenimiento de plantaciones navideñas guarda la verificación y no abre un pedido de dinero.' : ''}</p></section>
      <Visitas fila={fila} onGuardado={setFila} onError={setError} />
      {periodo.marca_visita ? <MarcaVisita fila={fila} marca={marca} onMarca={setMarca} onGuardado={setFila} onError={setError} /> : null}
      <ArchivosDelegacion fila={fila} onGuardado={setFila} onError={setError} />
      <ArchivosPersona fila={fila} onError={setError} />
      {periodo.pide_aviso ? <p className="nota" style={{ marginTop: 12 }}>{periodo.aviso ? `Aviso de término del ${fechaCorta(periodo.aviso)}.` : 'Sin aviso de término.'}</p> : null}
    </> : null}
  </Permitido>;
}

function Visitas({ fila, onGuardado, onError }: { fila: Expediente; onGuardado: (fila: Expediente) => void; onError: (texto: string) => void }) {
  const modo = fila.programa === 'PS' ? 'plantas' : 'carbono';
  const [ocupado, setOcupado] = useState(false);
  const [filasEspecieEstado, setFilasEspecieEstado] = useState<FilaEspecie[]>(() => filasEspecie([], modo));
  const [sitios, setSitios] = useState('');
  const [lluvia, setLluvia] = useState('');
  const [infiltracion, setInfiltracion] = useState('');
  const [pendiente, setPendiente] = useState('');
  const [plantas, setPlantas] = useState('');
  const [obras, setObras] = useState('');
  const visitas = fila.periodo?.visitas || [];
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    const archivo = datos.get('archivo');
    if (!(archivo instanceof File) || !archivo.name) {
      onError('Elige el PDF de la minuta');
      return;
    }
    const medicion: MedicionGuardada = {};
    if (fila.programa === 'CC') {
      if (sitios.trim()) medicion.sitios = sitios.trim();
      const inventario = inventarioLimpio(filasEspecieEstado, 'carbono');
      if (inventario.length) medicion.inventario = inventario;
    } else if (fila.programa === 'PSA') {
      if (lluvia.trim()) medicion.lluvia = lluvia.trim();
      if (infiltracion.trim()) medicion.infiltracion = infiltracion.trim();
      if (pendiente.trim()) medicion.pendiente = pendiente.trim();
    } else if (fila.programa === 'RHF') {
      if (plantas.trim()) medicion.plantas_vistas = plantas.trim();
      if (obras.trim()) medicion.obras_suelo = obras.trim();
    } else if (fila.programa === 'PS') {
      const inventario = inventarioLimpio(filasEspecieEstado, 'plantas');
      if (inventario.length) medicion.inventario = inventario;
    }
    if (Object.keys(medicion).length) datos.set('medicion', JSON.stringify(medicion));
    setOcupado(true);
    try {
      onGuardado(await apiTramite<Expediente>(`/delegacion/seguimiento/${fila.id}/visitas`, { method: 'POST', body: datos }));
      onError('');
      formulario.reset();
      setFilasEspecieEstado(filasEspecie([], modo));
      setSitios('');
      setLluvia('');
      setInfiltracion('');
      setPendiente('');
      setPlantas('');
      setObras('');
    } catch (causa) {
      onError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  return <section className="bloque">
    <h2>Visitas de este periodo</h2>
    <div className="opciones" style={{ marginTop: 12 }}>
      {visitas.map((visita) => <div className="compromiso" key={visita.id}>
        <p>{fechaCorta(visita.fecha)} · {visita.cierre ? 'Verificación de conclusión' : 'Acompañamiento'}{textoMedicion(fila.programa, visita.medicion) ? <><br /><span className="nota">{textoMedicion(fila.programa, visita.medicion)}</span></> : null}</p>
        <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${visita.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button>
      </div>)}
      {visitas.length === 0 ? <p className="nota">Sin visitas registradas. La visita del dictamen no se repite aquí.</p> : null}
    </div>
    <form onSubmit={guardar}>
      <div className="grupo" style={{ marginTop: 14 }}>
        <label className="campo">Fecha<input type="date" name="fecha" required /></label>
        <label className="campo">Minuta de la visita<input type="file" name="archivo" accept="application/pdf,.pdf" /></label>
        {fila.programa === 'CC' ? <label className="campo">Sitios medidos<input type="number" min="0" step="1" inputMode="numeric" value={sitios} onChange={(evento) => { if (esEntero(evento.target.value)) setSitios(evento.target.value); }} /></label> : null}
        {fila.programa === 'PSA' ? <>
          <label className="campo">Lluvia del periodo (mm)<input type="number" min="0" step="any" value={lluvia} onChange={(evento) => setLluvia(evento.target.value)} /></label>
          <label className="campo">Infiltración del suelo (mm/h)<input type="number" min="0" step="any" value={infiltracion} onChange={(evento) => setInfiltracion(evento.target.value)} /></label>
          <label className="campo">Pendiente (%)<input type="number" min="0" step="any" value={pendiente} onChange={(evento) => setPendiente(evento.target.value)} /></label>
        </> : null}
        {fila.programa === 'RHF' ? <>
          <label className="campo">Plantas vistas<input type="number" min="0" step="1" value={plantas} onChange={(evento) => setPlantas(evento.target.value)} /></label>
          <label className="campo">Obras de suelo vistas<input type="number" min="0" step="1" value={obras} onChange={(evento) => setObras(evento.target.value)} /></label>
        </> : null}
      </div>
      {fila.programa === 'CC' || fila.programa === 'PS' ? <TablaEspecies modo={modo} filas={filasEspecieEstado} onChange={setFilasEspecieEstado} /> : null}
      <p className="nota" style={{ marginTop: 12 }}>{fila.programa === 'CC' ? 'Esta fecha guarda sus propias filas. Las de las visitas ya guardadas permanecen. La tonelada la calcula el otro módulo.' : fila.programa === 'PSA' ? 'Esta fecha guarda su lluvia, su infiltración y su pendiente. La cuenca y el polígono siguen en la visita inicial. El metro cúbico no se escribe aquí.' : fila.programa === 'PS' ? 'Cada fecha guarda sus especies y sus plantas. Los empleos no se anotan en esta minuta.' : fila.programa === 'RHF' ? 'Esta fecha guarda las plantas y las obras de suelo vistas. Ese conteo no es un umbral de la convocatoria.' : 'Guardar agrega una fila. El formulario sigue disponible para la siguiente visita.'}</p>
      <button className="btn btn-outline" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar visita'}</button>
    </form>
  </section>;
}

function MarcaVisita({ fila, marca, onMarca, onGuardado, onError }: { fila: Expediente; marca: string; onMarca: (valor: string) => void; onGuardado: (fila: Expediente) => void; onError: (texto: string) => void }) {
  const [ocupado, setOcupado] = useState(false);
  const [resultado, setResultado] = useState('');
  const [causa, setCausa] = useState('');
  const [superficie, setSuperficie] = useState('');
  const visitas = fila.periodo?.visitas || [];
  const resuelta = visitas.find((visita) => visita.resultado);
  const marcada = visitas.find((visita) => visita.cierre);
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const objetivo = marca || (marcada ? String(marcada.id) : '');
    if (!objetivo) {
      onError('Elige la minuta de la visita de cierre');
      return;
    }
    if (!resultado) {
      onError('El resultado de la visita es cumplió, proporcional o incumplimiento');
      return;
    }
    const datos = new FormData();
    datos.set('resultado', resultado);
    datos.set('causa', causa);
    datos.set('superficie', superficie);
    setOcupado(true);
    try {
      onGuardado(await apiTramite<Expediente>(`/delegacion/seguimiento/${fila.id}/visitas/${objetivo}`, { method: 'POST', body: datos }));
      onError('');
    } catch (causaError) {
      onError(mensaje(causaError));
    } finally {
      setOcupado(false);
    }
  }
  const caso = fila.periodo?.reintegro;
  const texto = resuelta?.resultado === 'incumplimiento'
    ? `Hallazgo del ${fechaCorta(resuelta.fecha)}. ${caso?.titulo || 'El caso está en reintegro'}. El resultado queda registrado una vez.`
    : resuelta?.resultado === 'proporcional'
      ? `Verificación del ${fechaCorta(resuelta.fecha)}. Superficie acreditada ${resuelta.superficie_acreditada ?? ''} ha. La segunda ministración es la parte proporcional. La marca queda registrada una vez.`
      : resuelta
        ? `Verificación del ${fechaCorta(resuelta.fecha)}. Los objetivos quedaron cumplidos. La marca queda registrada una vez.`
        : marcada
          ? `Verificación del ${fechaCorta(marcada.fecha)}. La marca queda registrada una vez. Las demás visitas siguen como acompañamiento.`
          : '';
  return <section className="bloque">
    <h2>Resultado de la visita de cierre</h2>
    {texto ? <p className="nota" style={{ marginTop: 12 }}>{texto}</p> : <form onSubmit={guardar}>
      <label className="campo" style={{ marginTop: 12 }}>Visita
        <select value={marca} onChange={(evento) => onMarca(evento.target.value)}>
          <option value="">Elige la visita</option>
          {visitas.map((visita) => <option key={visita.id} value={visita.id}>{fechaCorta(visita.fecha)}</option>)}
        </select>
      </label>
      <div className="opciones" style={{ marginTop: 12 }}>
        <label className="opcion"><input type="radio" name="resultado" checked={resultado === 'cumplio'} onChange={() => setResultado('cumplio')} /> Se cumplió la superficie asignada</label>
        <label className="opcion"><input type="radio" name="resultado" checked={resultado === 'proporcional'} onChange={() => setResultado('proporcional')} /> Se acreditó el 70 % o más, y menos del 100 %</label>
        <label className="opcion"><input type="radio" name="resultado" checked={resultado === 'incumplimiento'} onChange={() => setResultado('incumplimiento')} /> No se cumplió</label>
      </div>
      {resultado === 'proporcional' || (resultado === 'incumplimiento' && causa === 'superficie') ? <label className="campo" style={{ marginTop: 12 }}>Superficie acreditada, en hectáreas<input value={superficie} onChange={(evento) => setSuperficie(evento.target.value)} inputMode="decimal" required /></label> : null}
      {resultado === 'incumplimiento' ? <div className="opciones" style={{ marginTop: 12 }}>
        <label className="opcion"><input type="radio" name="causa" checked={causa === 'reglas'} onChange={() => setCausa('reglas')} /> Incumplimiento de la convocatoria, las reglas o el contrato de adhesión</label>
        <label className="opcion"><input type="radio" name="causa" checked={causa === 'falsa'} onChange={() => setCausa('falsa')} /> Información falsa, o conflicto de propiedad, posesión o litigio</label>
        <label className="opcion"><input type="radio" name="causa" checked={causa === 'desistimiento'} onChange={() => setCausa('desistimiento')} /> Desistimiento del apoyo</label>
        <label className="opcion"><input type="radio" name="causa" checked={causa === 'superficie'} onChange={() => setCausa('superficie')} /> Actividades menores al 70 % de la superficie asignada</label>
      </div> : null}
      <p className="nota" style={{ marginTop: 12 }}>Con el 70 % o más, la segunda ministración es la parte proporcional y lo ya pagado no se regresa. Por debajo de ese porcentaje, o por otra causa de la lista, el caso pasa al comité y la segunda ministración no se pide.</p>
      <button className="btn btn-primary" disabled={ocupado || visitas.length === 0} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar hallazgo'}</button>
    </form>}
  </section>;
}

function ArchivosDelegacion({ fila, onGuardado, onError }: { fila: Expediente; onGuardado: (fila: Expediente) => void; onError: (texto: string) => void }) {
  const [ocupado, setOcupado] = useState(false);
  const piezas = fila.periodo?.archivos_delegacion || [];
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    const elegida = piezas.find((pieza) => {
      const archivo = datos.get(pieza.clave);
      return archivo instanceof File && archivo.name;
    });
    if (!elegida) {
      onError('Elige el PDF del cierre');
      return;
    }
    const cuerpo = new FormData();
    cuerpo.set('clave', elegida.clave);
    cuerpo.set('archivo', datos.get(elegida.clave) as File);
    setOcupado(true);
    try {
      onGuardado(await apiTramite<Expediente>(`/delegacion/seguimiento/${fila.id}/archivo`, { method: 'POST', body: cuerpo }));
      onError('');
      formulario.reset();
    } catch (causa) {
      onError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  if (piezas.length === 0) return null;
  return <section className="bloque">
    <h2>Cierre de la delegación</h2>
    <form onSubmit={guardar}>
      <div className="opciones" style={{ marginTop: 12 }}>
        {piezas.map((pieza) => <label key={pieza.clave} className="campo">{pieza.titulo}
          {pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button> : <span className="nota">Sin archivo</span>}
          <input type="file" name={pieza.clave} accept="application/pdf,.pdf" />
        </label>)}
      </div>
      <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar cierre'}</button>
    </form>
  </section>;
}

function ArchivosPersona({ fila, onError }: { fila: Expediente; onError: (texto: string) => void }) {
  const piezas = fila.periodo?.archivos_persona || [];
  if (piezas.length === 0) return null;
  return <section className="bloque">
    <h2>Archivos de la persona beneficiaria</h2>
    <div className="opciones" style={{ marginTop: 12 }}>
      {piezas.map((pieza) => <div className="compromiso" key={pieza.clave}>
        <p>{pieza.titulo}</p>
        {pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button> : <span className="estado espera">Sin archivo</span>}
      </div>)}
    </div>
  </section>;
}

export function BandejaSeguimiento() {
  const [filas, setFilas] = useState<Resumen[]>([]);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  useEffect(() => {
    if (leerCuenta()?.puesto === 'seguimiento') apiTramite<Resumen[]>('/seguimiento/solicitudes').then(setFilas).catch((causa) => setError(mensaje(causa))).finally(() => setCargando(false));
  }, []);
  return <Permitido puesto="seguimiento">
    <h1>Paquetes de seguimiento</h1>
    <p className="subtitle">En esta pantalla se consulta lo que ya está en cada expediente de este periodo. La visita y su minuta las sube la delegación. El informe o el entregable lo sube la persona beneficiaria, según el programa.</p>
    {error ? <p className="aviso">{error}</p> : cargando ? <p>Cargando expedientes...</p> : <div className="tabla" style={{ overflowX: 'auto' }}><table>
      <thead><tr><th>Folio</th><th>Persona</th><th>Programa</th><th>Visitas</th><th>Paquete</th><th></th></tr></thead>
      <tbody>{filas.map((fila) => <tr key={fila.id}>
        <td>{fila.folio || 'Sin folio'}</td>
        <td>{fila.nombre_solicitante}</td>
        <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
        <td>{textoVisitas(fila.visitas)}</td>
        <td><span className={fila.marca === 'completo' ? 'estado' : 'estado espera'}>{textoPaquete(fila)}</span></td>
        <td><Link className="btn btn-outline" to={`/tramite/seguimiento/${fila.id}`}>Abrir</Link></td>
      </tr>)}</tbody>
    </table>{filas.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay expedientes en seguimiento.</p> : null}</div>}
  </Permitido>;
}

export function ExpedienteSeguimiento() {
  const { id = '' } = useParams();
  const [fila, setFila] = useState<Expediente | null>(null);
  const [error, setError] = useState('');
  const [marca, setMarca] = useState('');
  const [ocupado, setOcupado] = useState(false);
  async function cargar() {
    const actual = await apiTramite<Expediente>(`/seguimiento/solicitudes/${id}`);
    setFila(actual);
    setMarca(actual.periodo?.marca === 'completo' || actual.periodo?.marca === 'pendiente' ? actual.periodo.marca : 'pendiente');
  }
  useEffect(() => { cargar().catch((causa) => setError(mensaje(causa))); }, [id]);
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const datos = new FormData();
    datos.set('marca', marca);
    setOcupado(true);
    try {
      const actual = await apiTramite<Expediente>(`/seguimiento/solicitudes/${id}/informe`, { method: 'POST', body: datos });
      setFila(actual);
      setError('');
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  if (!fila && !error) return <Permitido puesto="seguimiento"><p>Cargando expediente...</p></Permitido>;
  const periodo = fila?.periodo;
  return <Permitido puesto="seguimiento">
    <Link className="btn btn-outline" to="/tramite/seguimiento">Volver</Link>
    <h1>{fila?.nombre_solicitante || 'Expediente'}{fila?.folio ? ` · ${fila.folio}` : ''}</h1>
    <p className="subtitle">En esta pantalla se consulta el paquete de este periodo. Con la marca en completo la delegación puede pedir la segunda ministración.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {fila && periodo ? <>
      <section className="bloque"><p className="nota">{fila.nombre_predio || 'Sin predio'} · {PROGRAMAS[fila.programa] || fila.programa}</p></section>
      <section className="bloque">
        <h2>Archivos de este periodo</h2>
        {periodo.pide_aviso ? <p className="compromiso" style={{ marginTop: 12 }}>Aviso de término <span className={periodo.aviso ? 'estado' : 'estado vacio'}>{periodo.aviso ? fechaCorta(periodo.aviso) : 'Sin aviso'}</span></p> : null}
        <div className="opciones" style={{ marginTop: 12 }}>
          {periodo.visitas.map((visita) => <div className="compromiso" key={visita.id}>
            <p>{fechaCorta(visita.fecha)} · {visita.resultado === 'incumplimiento' ? 'Hallazgo de reintegro' : visita.resultado === 'proporcional' ? 'Verificación parcial' : visita.cierre ? 'Verificación de conclusión' : 'Acompañamiento'}{textoMedicion(fila.programa, visita.medicion) ? <><br /><span className="nota">{textoMedicion(fila.programa, visita.medicion)}</span></> : null}</p>
            <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${visita.documento_id}`).catch((causa) => setError(mensaje(causa)))}>Ver archivo</button>
          </div>)}
          {[...periodo.archivos_persona, ...periodo.archivos_delegacion].map((pieza) => <div className="compromiso" key={pieza.clave}>
            <p>{pieza.titulo}</p>
            {pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => setError(mensaje(causa)))}>Ver archivo</button> : <span className="estado espera">Sin archivo</span>}
          </div>)}
        </div>
      </section>
      <section className="bloque">
        <h2>Marca del paquete</h2>
        {periodo.reintegro ? <p className="nota" style={{ marginTop: 12 }}>El hallazgo de la delegación está en reintegro. Este paquete no se marca completo. Acuerdo: {periodo.reintegro.acuerdo ? `${periodo.reintegro.acuerdo}${periodo.reintegro.fecha_acuerdo ? `, ${fechaCorta(periodo.reintegro.fecha_acuerdo)}` : ''}` : 'Sin acuerdo'}.</p> : periodo.marca === 'completo' ? <p className="nota" style={{ marginTop: 12 }}>Paquete completo. La marca queda registrada una vez. La delegación puede pedir la segunda ministración cuando el aviso del primer pago ya está guardado.</p> : <form onSubmit={guardar}>
          <div className="opciones" style={{ marginTop: 12 }}>
            <label className="opcion"><input type="radio" name="marca" checked={marca === 'completo'} onChange={() => setMarca('completo')} /> Completo</label>
            <label className="opcion"><input type="radio" name="marca" checked={marca === 'pendiente'} onChange={() => setMarca('pendiente')} /> Pendiente</label>
          </div>
          <p className="nota" style={{ marginTop: 12 }}>La marca completo queda cuando el cierre de este programa ya está en el expediente.</p>
          <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar marca'}</button>
        </form>}
      </section>
    </> : null}
  </Permitido>;
}

function textoPersona(programa: string, navidad: boolean) {
  if (programa === 'CC') return 'En esta pantalla se registra el aviso de que las actividades terminaron y el informe FO-PB-509-A. La visita de verificación y su minuta las registra la delegación.';
  if (programa === 'PSA') return 'En esta pantalla se entrega, al terminar los trabajos, el informe final junto con la comprobación de gastos. El 60 % es la parte del dinero asignado que se aplica a obras de conservación. Las visitas las registra la delegación durante el apoyo.';
  if (programa === 'MFS') return 'En esta pantalla se entrega la copia del estudio que abre la segunda ministración. En certificación el archivo es la solicitud de auditoría o el plan de auditoría.';
  if (navidad) return 'En esta pantalla se registra el aviso de que las actividades terminaron. El mantenimiento de plantaciones navideñas avisa el término y no recibe dinero.';
  return 'En esta pantalla se registra el aviso de que las actividades terminaron. El formato de verificación y las minutas de acompañamiento los registra la delegación.';
}

function notaPersona(programa: string, navidad: boolean, superficie: string) {
  if (programa === 'CC') return `Capturando Carbono${superficie ? ` · ${superficie} ha` : ''}. Las actividades se concluyen a más tardar el 13 de noviembre. Con el informe firmado, o con la minuta de la delegación, el expediente queda listo para el segundo pago.`;
  if (programa === 'PSA') return 'Estos cuatro archivos forman un solo paquete de cierre. El plazo llega al último día de vigencia del contrato. El segundo cheque espera el paquete y una minuta marcada como verificación.';
  if (programa === 'MFS') return 'Si el entregable no queda acreditado, el reintegro es del 100 % de lo ministrado. La visita de verificación, si se realiza, la registra la delegación.';
  if (navidad) return 'El mantenimiento de plantaciones navideñas avisa el término y no recibe dinero.';
  return 'La persona avisa el término. La delegación sube la verificación y las minutas de acompañamiento.';
}

function tituloArchivos(programa: string) {
  if (programa === 'CC') return 'Informe FO-PB-509-A';
  if (programa === 'PSA') return 'Paquete de cierre';
  if (programa === 'MFS') return 'Entregable';
  return 'Archivos';
}

function botonArchivos(programa: string) {
  if (programa === 'CC') return 'Guardar informe';
  if (programa === 'MFS') return 'Guardar entregable';
  return 'Guardar archivos';
}

export function PeriodoBeneficiario<T extends { id: number; nombre_predio?: string; programa: string; superficie_ha?: string | number | null; periodo?: Periodo }>({ fila, onCambio, onError }: { fila: T; onCambio: (fila: T) => void; onError: (texto: string) => void }) {
  const periodo = fila.periodo;
  const [ocupado, setOcupado] = useState(false);
  const [fecha, setFecha] = useState(periodo?.aviso || '');
  if (!periodo?.abierto) return null;
  const verificacion = periodo.visitas.some((visita) => visita.cierre);
  const muestraVisitas = (fila.programa === 'RHF' || fila.programa === 'PS') && (periodo.visitas.length > 0 || periodo.archivos_delegacion.some((pieza) => pieza.documento_id));
  const pideArchivo = periodo.archivos_persona.length > 0 && !(fila.programa === 'CC' && verificacion);
  async function avisar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const datos = new FormData();
    datos.set('fecha', fecha);
    setOcupado(true);
    try {
      onCambio(await apiTramite<T>(`/solicitudes/${fila.id}/aviso`, { method: 'POST', body: datos }));
      onError('');
    } catch (causa) {
      onError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    const elegidas = (periodo?.archivos_persona || []).filter((pieza) => {
      const archivo = datos.get(pieza.clave);
      return archivo instanceof File && archivo.name;
    });
    if (elegidas.length === 0) {
      onError('Elige el PDF del cierre');
      return;
    }
    setOcupado(true);
    try {
      let actual: T | null = null;
      for (const pieza of elegidas) {
        const cuerpo = new FormData();
        cuerpo.set('clave', pieza.clave);
        cuerpo.set('archivo', datos.get(pieza.clave) as File);
        actual = await apiTramite<T>(`/solicitudes/${fila.id}/informe`, { method: 'POST', body: cuerpo });
      }
      if (actual) onCambio(actual);
      onError('');
      formulario.reset();
    } catch (causa) {
      onError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  const superficie = fila.superficie_ha == null ? '' : String(fila.superficie_ha);
  return <>
    <section className="bloque">
      <h2>Seguimiento{fila.nombre_predio ? ` · ${fila.nombre_predio}` : ''}</h2>
      <p className="nota">{textoPersona(fila.programa, periodo.navidad)}</p>
      <p className="nota" style={{ marginTop: 12 }}>{notaPersona(fila.programa, periodo.navidad, superficie)}</p>
    </section>
    {periodo.reintegro?.aviso ? <section className="bloque">
      <h2>Aviso de reintegro</h2>
      <p className="nota" style={{ marginTop: 12 }}>El monto por reintegrar es {pesos(periodo.reintegro.monto)}. La cuenta de PROBOSQUE es {periodo.reintegro.banco}, CLABE {periodo.reintegro.clabe}. El depósito se hace fuera de esta pantalla. Aviso del {fechaCorta(periodo.reintegro.aviso)}.</p>
      {periodo.reintegro.deposito ? <p className="nota" style={{ marginTop: 12 }}>Depósito registrado el {fechaCorta(periodo.reintegro.deposito)}.</p> : null}
    </section> : null}
    {periodo.pide_aviso ? <section className="bloque">
      <h2>Aviso de término</h2>
      {periodo.aviso ? <p className="nota" style={{ marginTop: 12 }}>Aviso del {fechaCorta(periodo.aviso)}. La fecha queda registrada una vez.</p> : <form onSubmit={avisar}>
        <label className="campo" style={{ marginTop: 12 }}>Fecha del aviso<input type="date" value={fecha} onChange={(evento) => setFecha(evento.target.value)} required /></label>
        <p className="nota" style={{ marginTop: 12 }}>El aviso lo registra la persona. Queda aunque el informe todavía no esté. La llegada de los archivos no lo genera sola.</p>
        <button className="btn btn-outline" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Registrar aviso'}</button>
      </form>}
    </section> : null}
    {fila.programa === 'CC' && verificacion ? <section className="bloque">
      <h2>Informe FO-PB-509-A</h2>
      <p className="nota" style={{ marginTop: 12 }}>La delegación ya guardó la minuta de verificación. Este archivo no se pide otra vez.</p>
    </section> : null}
    {pideArchivo ? <section className="bloque">
      <h2>{tituloArchivos(fila.programa)}</h2>
      <form onSubmit={guardar}>
        <div className="opciones" style={{ marginTop: 12 }}>
          {periodo.archivos_persona.map((pieza) => <div className="campo" key={pieza.clave}>{fila.programa === 'CC' ? 'Informe firmado' : pieza.titulo}
            {pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button> : <>
              <span className="nota">Sin archivo</span>
              <input type="file" name={pieza.clave} accept="application/pdf,.pdf" />
            </>}
          </div>)}
        </div>
        <p className="nota" style={{ marginTop: 12 }}>{fila.programa === 'CC'
          ? 'El informe lo firman la persona beneficiaria y el personal comisionado. Si la delegación ya guardó la minuta de verificación, este archivo no se pide otra vez.'
          : fila.programa === 'PSA'
            ? 'El informe incluye la comprobación: facturas, listas de raya y fotografías. Se guardan en este cierre, cuando los trabajos ya terminaron. Durante el año la persona no va subiendo estos papeles visita por visita.'
            : 'En certificación esta casilla pide la solicitud de auditoría o el plan de auditoría, y la segunda ministración es del 50 %.'}</p>
        {periodo.archivos_persona.some((pieza) => !pieza.documento_id) ? <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : botonArchivos(fila.programa)}</button> : <p className="nota" style={{ marginTop: 12 }}>El archivo ya está en el expediente.</p>}
      </form>
    </section> : null}
    {muestraVisitas ? <section className="bloque">
      <h2>Lo que ya está en el expediente</h2>
      <div className="opciones" style={{ marginTop: 12 }}>
        {periodo.visitas.map((visita) => <div className="compromiso" key={visita.id}>
          <p>{fechaCorta(visita.fecha)} · {visita.cierre ? 'Verificación de conclusión' : 'Minuta de acompañamiento'}<br /><span className="nota">La elaboró la delegación.{textoMedicion(fila.programa, visita.medicion) ? ` ${textoMedicion(fila.programa, visita.medicion)}` : ''}</span></p>
          <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${visita.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button>
        </div>)}
        {periodo.archivos_delegacion.filter((pieza) => pieza.documento_id).map((pieza) => <div className="compromiso" key={pieza.clave}>
          <p>{pieza.titulo}<br /><span className="nota">La elaboró la delegación.</span></p>
          <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button>
        </div>)}
      </div>
    </section> : null}
    {periodo.marca ? <p style={{ marginTop: 12 }}><span className={periodo.marca === 'completo' ? 'estado' : 'estado espera'}>{periodo.marca === 'completo' ? 'Paquete completo' : 'Paquete pendiente'}</span></p> : null}
  </>;
}
