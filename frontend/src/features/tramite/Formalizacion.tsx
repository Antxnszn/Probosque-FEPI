import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { abrirArchivo, apiTramite, leerCuenta, pesosDe, PROGRAMAS } from './cliente';
import { MapaPoligono } from './MapaPoligono';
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

export function BandejaSeguimiento() {
  const { filas, error, cargando } = usarLista('/seguimiento/solicitudes', 'seguimiento');
  return <Permitido puesto="seguimiento"><h1>Seguimiento</h1><p className="subtitle">En esta pantalla están los contratos ya formalizados. Cada expediente muestra los compromisos y la verificación de su programa.</p>{error ? <p className="aviso">{error}</p> : cargando ? <p>Cargando expedientes...</p> : <Tabla filas={filas} destino="/tramite/seguimiento" />}</Permitido>;
}

export function ExpedienteSeguimiento() {
  const { id = '' } = useParams();
  const [fila, setFila] = useState<Expediente | null>(null);
  const [error, setError] = useState('');
  async function cargar() {
    setFila(await apiTramite<Expediente>(`/seguimiento/solicitudes/${id}`));
  }
  useEffect(() => { cargar().catch((causa) => setError(mensaje(causa))); }, [id]);
  async function marcar(compromiso: Compromiso, marcado: boolean) {
    const datos = new FormData();
    datos.set('marcado', marcado ? 'si' : 'no');
    try {
      setFila(await apiTramite<Expediente>(`/seguimiento/compromisos/${compromiso.id}`, { method: 'POST', body: datos }));
      setError('');
    } catch (causa) {
      setError(mensaje(causa));
    }
  }
  if (!fila && !error) return <Permitido puesto="seguimiento"><p>Cargando expediente...</p></Permitido>;
  return <Permitido puesto="seguimiento">
    <Link className="btn btn-outline" to="/tramite/seguimiento">Volver</Link>
    <h1>{fila?.nombre_solicitante || 'Expediente'}</h1>
    <p className="subtitle">En esta pantalla se consulta el expediente ya formalizado, se guarda la verificación de este programa y se marca el informe final. Si queda pendiente, la corrección queda escrita junto al archivo. Con el informe aprobado se registra el cierre, la terminación o el reintegro.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {fila ? <DatosExpediente fila={fila} onError={setError} /> : null}
    {fila?.contrato ? <section className="bloque"><h2>Compromisos</h2>
      {fila.contrato.compromisos.map((item) => <div key={item.id} style={{ display: 'flex', gap: 12, alignItems: 'center', marginTop: 10, flexWrap: 'wrap' }}>
        <label className="nota" style={{ display: 'flex', gap: 8, alignItems: 'center', flex: 1 }}><input type="checkbox" checked={item.marcado} onChange={(evento) => marcar(item, evento.target.checked)} />{item.texto}</label>
        <span className={item.marcado ? 'estado' : 'estado vacio'}>{textoMarca(item)}</span>
      </div>)}
      <p className="nota" style={{ marginTop: 12 }}>La marca muestra el avance. No cierra el apoyo.</p>
    </section> : null}
    {fila ? <VerificacionFila fila={fila} onGuardado={setFila} onError={setError} /> : null}
    {fila ? <InformeSeguimiento fila={fila} onGuardado={setFila} onError={setError} /> : null}
    {fila ? <CierreSeguimiento fila={fila} onGuardado={setFila} onError={setError} /> : null}
  </Permitido>;
}

function nombrePersona(persona: Solicitud['personas'][number]) {
  return [persona.nombre, persona.primer_apellido, persona.segundo_apellido].filter((parte) => parte && parte.trim()).join(' ');
}

function fechaCorta(valor: string) {
  const [anio, mes, dia] = valor.slice(0, 10).split('-');
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : valor;
}

function DatosExpediente({ fila, onError }: { fila: Expediente; onError: (texto: string) => void }) {
  const nucleo = fila.tipo === 'nucleo_agrario';
  const etiquetas = nucleo ? PAPELES_NUCLEO : PAPELES;
  const personas = nucleo
    ? [...(fila.personas || [])].sort((a, b) => ORDEN_NUCLEO.indexOf(a.papel) - ORDEN_NUCLEO.indexOf(b.papel))
    : (fila.personas || []);
  const datos: [string, string][] = [
    ['Predio', fila.nombre_predio || 'Sin predio'],
    ['Programa', PROGRAMAS[fila.programa] || fila.programa],
    ['Folio', fila.folio || 'Sin folio'],
    ['Municipio', fila.municipio || '—'],
    ['Delegación', fila.delegacion || '—'],
    ['Superficie', fila.superficie_ha ? `${fila.superficie_ha} ha` : '—'],
  ];
  const vertices = fila.vertices || [];
  return <section className="bloque">
    <h2>Datos del expediente</h2>
    <div className="review-grid">
      {datos.map(([etiqueta, valor]) => <div className="review-row" key={etiqueta}><dt>{etiqueta}</dt><dd>{valor}</dd></div>)}
    </div>
    {personas.length ? <div className="compromisos" style={{ marginTop: 14 }}>
      {personas.map((persona) => <div className="compromiso" key={persona.id || persona.papel}><p>{etiquetas[persona.papel] || persona.papel}</p><span>{nombrePersona(persona) || 'Sin nombre'}</span></div>)}
    </div> : null}
    <h2 style={{ marginTop: 18 }}>Polígono</h2>
    {vertices.length >= 3 ? <MapaPoligono className="mapa" lectura vertices={vertices} municipio={fila.municipio} /> : <p className="nota">Sin polígono.</p>}
    {fila.tiene_poligono ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/shapefile`).catch((causa) => onError(mensaje(causa)))}>Descargar shapefile</button> : null}
    {nucleo ? <NucleoAgrario fila={fila} onError={onError} /> : null}
    {fila.contrato?.documento_id ? <button type="button" className="btn btn-outline" style={{ marginTop: 14 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${fila.contrato?.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Contrato firmado</button> : null}
    {(fila.entregas || []).length ? <div style={{ marginTop: 14 }}>
      {(fila.entregas || []).map((item) => <p key={item.id}>{fechaCorta(item.fecha)}. {item.tipo}. Monto {pesosDe(item.monto)}.</p>)}
    </div> : null}
  </section>;
}

function NucleoAgrario({ fila, onError }: { fila: Expediente; onError: (texto: string) => void }) {
  return <div style={{ marginTop: 18 }}>
    <h2>Núcleo agrario</h2>
    <div className="opciones">
      {ACTAS_NUCLEO.map((acta) => {
        const archivo = (fila.archivos || []).find((item) => item.clase === acta.clase);
        return <div key={acta.clase} className="campo">
          <p>{archivo?.titulo || acta.titulo}</p>
          {archivo ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${archivo.id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button> : <span className="nota">Sin archivo</span>}
        </div>;
      })}
    </div>
  </div>;
}

function VerificacionFila({ fila, onGuardado, onError }: { fila: Expediente; onGuardado: (fila: Expediente) => void; onError: (texto: string) => void }) {
  const [ocupado, setOcupado] = useState(false);
  const piezas = fila.verificacion || [];
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    const elegidas = piezas.filter((pieza) => {
      const archivo = datos.get(pieza.clave);
      return archivo instanceof File && archivo.name;
    });
    if (elegidas.length === 0) {
      onError('Elige el PDF de la verificación');
      return;
    }
    setOcupado(true);
    try {
      let actual = fila;
      for (const pieza of elegidas) {
        const cuerpo = new FormData();
        cuerpo.set('clave', pieza.clave);
        cuerpo.set('archivo', datos.get(pieza.clave) as File);
        actual = await apiTramite<Expediente>(`/seguimiento/solicitudes/${fila.id}/verificacion`, { method: 'POST', body: cuerpo });
      }
      onGuardado(actual);
      onError('');
      formulario.reset();
    } catch (causa) {
      onError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  if (piezas.length === 0) return null;
  return <section className="bloque"><h2>Verificación</h2>
    <form onSubmit={guardar}>
      <div className="opciones">
        {piezas.map((pieza) => <div key={pieza.clave} className="campo">
          <label>{pieza.titulo}<input type="file" name={pieza.clave} accept="application/pdf,.pdf" /></label>
          {pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button> : <span className="nota">Sin archivo</span>}
        </div>)}
      </div>
      <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar verificación'}</button>
    </form>
  </section>;
}

function InformeSeguimiento({ fila, onGuardado, onError }: { fila: Expediente; onGuardado: (fila: Expediente) => void; onError: (texto: string) => void }) {
  const [ocupado, setOcupado] = useState(false);
  const piezas = fila.informe?.archivos || [];
  const completo = piezas.length > 0 && piezas.every((pieza) => pieza.documento_id);
  const marcaActual = fila.informe?.marca === 'aprobado' || fila.informe?.marca === 'pendiente' ? fila.informe.marca : '';
  const correccionActual = fila.informe?.correccion || '';
  const [marca, setMarca] = useState(marcaActual);
  const [correccion, setCorreccion] = useState(correccionActual);
  useEffect(() => { setMarca(marcaActual); }, [marcaActual]);
  useEffect(() => { setCorreccion(correccionActual); }, [correccionActual]);
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (marca !== 'aprobado' && marca !== 'pendiente') {
      onError('Elige la marca del informe');
      return;
    }
    const texto = correccion.trim();
    if (marca === 'pendiente' && !texto) {
      onError('Falta la corrección del informe');
      return;
    }
    const datos = new FormData();
    datos.set('marca', marca);
    datos.set('correccion', marca === 'pendiente' ? texto : '');
    setOcupado(true);
    try {
      onGuardado(await apiTramite<Expediente>(`/seguimiento/solicitudes/${fila.id}/informe`, { method: 'POST', body: datos }));
      onError('');
    } catch (causa) {
      onError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  if (piezas.length === 0) return null;
  return <section className="bloque"><h2>Informe final</h2>
    <p className="nota">Si el informe queda pendiente, la corrección queda escrita junto al archivo.</p>
    <div className="opciones">
      {piezas.map((pieza) => <div key={pieza.clave} className="campo">
        <p>{pieza.titulo}</p>
        {pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Ver archivo</button> : <span className="nota">Sin archivo</span>}
      </div>)}
    </div>
    {completo ? <form onSubmit={guardar}>
      <div className="opciones" style={{ marginTop: 14 }}>
        <label className="opcion"><input type="radio" name="marca" checked={marca === 'aprobado'} onChange={() => setMarca('aprobado')} /> Aprobado</label>
        <label className="opcion"><input type="radio" name="marca" checked={marca === 'pendiente'} onChange={() => setMarca('pendiente')} /> Pendiente</label>
      </div>
      {marca === 'pendiente' ? <label className="campo" style={{ marginTop: 14 }}>Qué se debe corregir<textarea value={correccion} maxLength={500} onChange={(evento) => setCorreccion(evento.target.value)} /></label> : null}
      <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar marca'}</button>
    </form> : <p className="nota" style={{ marginTop: 12 }}>La marca aparece cuando el informe ya está en el expediente.</p>}
  </section>;
}

const RESULTADOS: Record<string, string> = { cierre: 'Cierre', terminacion: 'Terminación', reintegro: 'Reintegro' };

function DescargasCierre({ fila, onError }: { fila: Expediente; onError: (texto: string) => void }) {
  const archivos = (fila.cierre?.archivos || []).filter((pieza) => pieza.documento_id);
  if (archivos.length === 0) return null;
  return <div className="compromisos" style={{ marginTop: 12 }}>
    {archivos.map((pieza) => <div key={pieza.clave} className="compromiso">
      <p>{pieza.titulo}</p>
      <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(mensaje(causa)))}>Descargar</button>
    </div>)}
  </div>;
}

function CierreSeguimiento({ fila, onGuardado, onError }: { fila: Expediente; onGuardado: (fila: Expediente) => void; onError: (texto: string) => void }) {
  const [ocupado, setOcupado] = useState(false);
  const [tipo, setTipo] = useState('');
  const cierre = fila.cierre;
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (tipo !== 'cierre' && tipo !== 'terminacion' && tipo !== 'reintegro') {
      onError('Elige el resultado del apoyo');
      return;
    }
    const datos = new FormData();
    datos.set('tipo', tipo);
    setOcupado(true);
    try {
      onGuardado(await apiTramite<Expediente>(`/seguimiento/solicitudes/${fila.id}/cierre`, { method: 'POST', body: datos }));
      onError('');
    } catch (causa) {
      onError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  return <section className="bloque"><h2>Resultado del apoyo</h2>
    <p className="nota">En este apartado se registra el cierre, la terminación o el reintegro cuando el informe está aprobado.</p>
    {cierre?.tipo ? <>
      <p style={{ marginTop: 12 }}><span className={cierre.tipo === 'reintegro' ? 'estado espera' : 'estado'}>{RESULTADOS[cierre.tipo] || cierre.tipo}</span></p>
      <p>{cierre.texto}</p>
      <DescargasCierre fila={fila} onError={onError} />
      <p className="nota" style={{ marginTop: 12 }}>Estos tres archivos quedan listos al registrar el resultado. Gestión documental y UIPPE los descargan. No se arman a mano.</p>
    </> : fila.informe?.marca === 'aprobado' ? <form onSubmit={guardar}>
      <div className="opciones" style={{ marginTop: 14 }}>
        <label className="opcion"><input type="radio" name="resultado" checked={tipo === 'cierre'} onChange={() => setTipo('cierre')} /> Cierre</label>
        <label className="opcion"><input type="radio" name="resultado" checked={tipo === 'terminacion'} onChange={() => setTipo('terminacion')} /> Terminación</label>
        <label className="opcion"><input type="radio" name="resultado" checked={tipo === 'reintegro'} onChange={() => setTipo('reintegro')} /> Reintegro</label>
      </div>
      <p className="nota" style={{ marginTop: 12 }}>En reintegro, el aviso dice que se requiere el reintegro y el sistema no lo cobra en un banco. En PSAHEM, el aviso agrega que el reintegro se registra hacia la cuenta del fideicomiso, sin conectarse a él.</p>
      <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar resultado'}</button>
    </form> : <p className="nota" style={{ marginTop: 12 }}>El cierre aparece cuando el informe está aprobado.</p>}
  </section>;
}
