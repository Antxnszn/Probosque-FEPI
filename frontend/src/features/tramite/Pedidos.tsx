import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useParams, useSearchParams } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { abrirArchivo, apiTramite, leerCuenta, pesosDe, PROGRAMAS } from './cliente';

type Fila = {
  id: number;
  solicitud_id: number;
  orden: number;
  folio: string;
  nombre_solicitante: string;
  nombre_predio: string;
  programa: string;
  delegacion: string;
  etiqueta: string;
  monto: string | null;
  medio: string;
  destino: string;
  pedido: string;
  puede_abrir: boolean;
  motivo: string;
  texto: string;
  pide_clabe: boolean;
  banco: string;
  cuenta: string;
  clabe: string;
  oficio_id: number | null;
  oficio_nombre: string;
  contrato_id: number | null;
  contrato_nombre: string;
  identificacion_id: number | null;
  identificacion_nombre: string;
  dictamen_id: number | null;
  dictamen_nombre: string;
  comprobante_id: number | null;
  comprobante_nombre: string;
  fecha_aviso: string | null;
};

const mensaje = (error: unknown) => error instanceof Error ? error.message : 'No se pudo completar la operación';

const MARCA_DELEGACION: Record<string, string> = {
  sin_oficio: 'Sin oficio',
  espera_informe: 'Espera el informe',
  espera_primero: 'Espera el primer pago',
  oficio: 'Oficio enviado',
  turnado: 'Turnado',
  avisado: 'Con aviso',
};

function Permitido({ puesto, children }: { puesto: string; children: ReactNode }) {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== puesto) return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

function fechaDe(valor: string) {
  const [anio, mes, dia] = valor.slice(0, 10).split('-');
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : valor;
}

function ministracion(fila: Fila) {
  const monto = fila.monto ? pesosDe(fila.monto) : '';
  const cheque = fila.programa === 'PSA' ? ' · cheque' : fila.medio === 'cheque_excepcional' ? ' · cheque excepcional' : '';
  return `${fila.etiqueta}${monto ? ` · ${monto}` : ''}${cheque}`;
}

function marcaDe(fila: Fila, papel: string) {
  if (papel === 'tecnica') {
    if (fila.pedido === 'oficio') return 'Oficio recibido';
    if (fila.pedido === 'turnado') return fila.destino === 'fiduciaria' ? 'Turnado a la fiduciaria' : 'Turnado a Finanzas';
    if (fila.pedido === 'avisado') return 'Con aviso';
  }
  if (papel === 'finanzas' || papel === 'fiduciaria') {
    if (fila.pedido === 'turnado') return 'Sin aviso';
    if (fila.pedido === 'avisado') return 'Con aviso';
  }
  return MARCA_DELEGACION[fila.pedido] || fila.pedido;
}

function accionDe(fila: Fila, papel: string) {
  if (papel === 'delegacion') return fila.pedido === 'sin_oficio';
  if (papel === 'tecnica') return fila.pedido === 'oficio';
  return fila.pedido === 'turnado';
}

function claseMarca(pedido: string) {
  if (pedido === 'avisado') return 'estado';
  if (pedido === 'espera_informe' || pedido === 'espera_primero') return 'estado vacio';
  return 'estado espera';
}

export function BandejaPedidosDelegacion() {
  return <Bandeja puesto="delegacion" ruta="/delegacion/pedidos" destino="/tramite/pedidos" titulo="Pedidos de pago" texto="En esta pantalla están las personas beneficiarias de esta delegación cuyo contrato de adhesión ya está en el expediente y a las que corresponde un pago. El oficio de solicitud de pago sale hacia el área técnica." nota="La segunda ministración se abre cuando el aviso del primer pago ya está guardado y seguimiento marcó completo el paquete de cierre. El pago del 100 % no tiene segunda ministración. El mantenimiento de plantaciones navideñas no tiene pedido de dinero." vacio="No hay contratos de adhesión con pago en esta delegación." columna="Pedido" papel="delegacion" />;
}

export function BandejaPedidosTecnica() {
  return <Bandeja puesto="area_tecnica" ruta="/tecnica/pedidos" destino="/tramite/pedidos" titulo="Oficios de pago" texto="En esta pantalla están los oficios de solicitud de pago que ya mandaron las delegaciones. Cada oficio se turna a Administración y Finanzas. En Pago por Servicios Ambientales el turno es a la fiduciaria." nota="Un oficio de segunda ministración entra cuando el primer aviso ya está guardado y el informe final está en el expediente. En Manejo Forestal el respaldo es la bitácora o la solicitud de auditoría." vacio="No hay oficios de solicitud de pago." columna="Turno" papel="tecnica" />;
}

export function BandejaPedidosFinanzas() {
  return <Bandeja puesto="administracion_finanzas" ruta="/finanzas/pedidos" destino="/tramite/finanzas/pedidos" titulo="Pedidos de pago" texto="En esta pantalla están las solicitudes de recurso que ya turnó el área técnica. El aviso guarda la fecha y el comprobante de la transferencia o del cheque que ya se emitió." nota="La segunda ministración entra con otra solicitud. Pago por Servicios Ambientales lo avisa la fiduciaria. Navidad no tiene pedido de dinero." vacio="No hay solicitudes de recurso turnadas." columna="Aviso" papel="finanzas" />;
}

export function BandejaPedidosFiduciaria() {
  return <Bandeja puesto="fiduciaria" ruta="/fiduciaria/pedidos" destino="/tramite/fiduciaria" titulo="Pedidos de cheque" texto="En esta pantalla están las solicitudes de cheque que ya turnó el área técnica. El aviso guarda la fecha y la póliza del cheque nominativo." nota="La delegación entrega el cheque. El cobro tiene tres meses. Otro cheque de este mismo pago solo procede con una causa justificada." vacio="No hay solicitudes de cheque." columna="Aviso" papel="fiduciaria" />;
}

function Bandeja({ puesto, ruta, destino, titulo, texto, nota, vacio, columna, papel }: { puesto: string; ruta: string; destino: string; titulo: string; texto: string; nota: string; vacio: string; columna: string; papel: string }) {
  const [filas, setFilas] = useState<Fila[]>([]);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  useEffect(() => {
    if (leerCuenta()?.puesto === puesto) apiTramite<Fila[]>(ruta).then(setFilas).catch((causa) => setError(mensaje(causa))).finally(() => setCargando(false));
  }, [puesto, ruta]);
  return <Permitido puesto={puesto}>
    <h1>{titulo}</h1>
    <p className="subtitle">{texto}</p>
    {error ? <p className="aviso">{error}</p> : cargando ? <p>Cargando pedidos...</p> : <div className="tabla" style={{ overflowX: 'auto' }}><table><thead><tr><th>Folio</th><th>Persona y predio</th><th>{papel === 'delegacion' ? 'Programa' : 'Delegación'}</th><th>Ministración</th><th>{columna}</th><th></th></tr></thead><tbody>
      {filas.map((fila) => <tr key={fila.id}>
        <td>{fila.folio || 'Sin folio'}</td>
        <td>{fila.nombre_solicitante}<br />{fila.nombre_predio || 'Sin predio'}</td>
        <td>{papel === 'delegacion' ? (PROGRAMAS[fila.programa] || fila.programa) : fila.delegacion}</td>
        <td>{ministracion(fila)}</td>
        <td><span className={claseMarca(fila.pedido)}>{marcaDe(fila, papel)}</span></td>
        <td>{fila.puede_abrir ? <Link className={accionDe(fila, papel) ? 'btn btn-primary' : 'btn btn-outline'} style={{ margin: '8px 0' }} to={`${destino}/${fila.solicitud_id}?orden=${fila.orden}`}>Abrir</Link> : null}</td>
      </tr>)}
    </tbody></table>{filas.length === 0 ? <p className="nota" style={{ padding: 16 }}>{vacio}</p> : null}</div>}
    <p className="nota" style={{ marginTop: 12 }}>{nota}</p>
  </Permitido>;
}

export function PaginaPedidos() {
  const puesto = leerCuenta()?.puesto;
  if (puesto === 'area_tecnica') return <BandejaPedidosTecnica />;
  if (puesto === 'delegacion') return <BandejaPedidosDelegacion />;
  return <Navigate to="/tramite" replace />;
}

export function PaginaPedido() {
  const puesto = leerCuenta()?.puesto;
  if (puesto === 'area_tecnica') return <PedidoTecnica />;
  if (puesto === 'delegacion') return <PedidoDelegacion />;
  return <Navigate to="/tramite" replace />;
}

export function PedidoDelegacion() {
  return <Detalle puesto="delegacion" ruta="/delegacion/pedidos" volver="/tramite/pedidos" papel="delegacion" texto="En esta pantalla está el oficio de solicitud de pago de esta ministración. El sistema lo genera con los datos del expediente. El oficio se turna al área técnica." />;
}

export function PedidoTecnica() {
  return <Detalle puesto="area_tecnica" ruta="/tecnica/pedidos" volver="/tramite/pedidos" papel="tecnica" texto="En esta pantalla está el oficio que mandó la delegación. El turno lleva la solicitud de recurso a quien emite el pago." />;
}

export function PedidoFinanzas() {
  return <Detalle puesto="administracion_finanzas" ruta="/finanzas/pedidos" volver="/tramite/finanzas/pedidos" papel="finanzas" texto="En esta pantalla está la solicitud de recurso que turnó el área técnica. La transferencia o el cheque ya se hizo fuera del sistema. El aviso guarda la fecha y el comprobante de esa emisión." />;
}

export function PedidoFiduciaria() {
  return <Detalle puesto="fiduciaria" ruta="/fiduciaria/pedidos" volver="/tramite/fiduciaria" papel="fiduciaria" texto="En esta pantalla está la solicitud de cheque que turnó el área técnica. El cheque ya se emitió fuera del sistema. El aviso guarda la fecha y la póliza." />;
}

function Archivo({ solicitudId, archivoId, nombre, onError }: { solicitudId: number; archivoId: number | null; nombre: string; onError: (texto: string) => void }) {
  if (!archivoId) return <span className="nota">Sin archivo</span>;
  return <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitudId}/archivos/${archivoId}`).catch((causa) => onError(mensaje(causa)))}>{nombre || 'Ver archivo'}</button>;
}

function Detalle({ puesto, ruta, volver, papel, texto }: { puesto: string; ruta: string; volver: string; papel: string; texto: string }) {
  const { id = '' } = useParams();
  const [params] = useSearchParams();
  const orden = params.get('orden') || '1';
  const [fila, setFila] = useState<Fila | null>(null);
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const [elegido, setElegido] = useState('');
  useEffect(() => {
    setFila(null);
    apiTramite<Fila>(`${ruta}/${id}?orden=${orden}`).then(setFila).catch((causa) => setError(mensaje(causa)));
  }, [id, orden, ruta]);
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    setOcupado(true);
    try {
      setFila(await apiTramite<Fila>(papel === 'tecnica' ? `${ruta}/${id}/turnar` : `${ruta}/${id}`, { method: 'POST', body: datos }));
      setElegido('');
      setError('');
      formulario.reset();
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  if (!fila && !error) return <Permitido puesto={puesto}><p>Cargando pedido...</p></Permitido>;
  const cheque = fila?.medio === 'cheque' || fila?.medio === 'cheque_excepcional';
  return <Permitido puesto={puesto}>
    <Link className="btn btn-outline" to={volver}>Volver</Link>
    <h1>{fila ? `${fila.nombre_solicitante} · ${fila.folio || 'Sin folio'}` : 'Pedido de pago'}</h1>
    <p className="subtitle">{texto}</p>
    {error ? <p className="aviso">{error}</p> : null}
    {fila ? <>
      <section className="bloque"><p className="nota">{fila.nombre_predio || 'Sin predio'} · {PROGRAMAS[fila.programa] || fila.programa} · {ministracion(fila)}. {fila.texto}</p>
        {papel === 'delegacion' || papel === 'tecnica' ? <div className="grupo" style={{ marginTop: 12 }}>
          <label className="campo">Ministración<input readOnly value={fila.etiqueta} /></label>
          <label className="campo">Monto<input readOnly value={fila.monto ? pesosDe(fila.monto) : 'Sin monto'} /></label>
        </div> : null}
      </section>
      {fila.motivo && fila.pedido !== 'avisado' ? <section className="bloque"><span className={claseMarca(fila.pedido)}>{marcaDe(fila, papel)}</span><p className="nota" style={{ marginTop: 12 }}>{fila.motivo}</p></section> : null}
      {papel !== 'delegacion' || fila.oficio_id ? <section className="bloque">
        <h2>{papel === 'delegacion' ? 'Oficio enviado' : 'Pedido recibido'}</h2>
        <div className="opciones" style={{ marginTop: 12 }}>
          <div className="campo">Oficio de la delegación<Archivo solicitudId={fila.solicitud_id} archivoId={fila.oficio_id} nombre={fila.oficio_nombre} onError={setError} /></div>
          <div className="campo">Contrato de adhesión<Archivo solicitudId={fila.solicitud_id} archivoId={fila.contrato_id} nombre={fila.contrato_nombre} onError={setError} /></div>
          {fila.programa === 'PSA' && papel === 'tecnica' ? <>
            <div className="campo">Identificación oficial<Archivo solicitudId={fila.solicitud_id} archivoId={fila.identificacion_id} nombre={fila.identificacion_nombre} onError={setError} /></div>
            <div className="campo">Dictamen<Archivo solicitudId={fila.solicitud_id} archivoId={fila.dictamen_id} nombre={fila.dictamen_nombre} onError={setError} /></div>
          </> : null}
        </div>
        {fila.pide_clabe && (papel === 'tecnica' || papel === 'finanzas') ? <div className="grupo tres" style={{ marginTop: 14 }}>
          <div className="campo">Banco<span className="nota">{fila.banco || 'Sin banco'}</span></div>
          <div className="campo">Número de cuenta<span className="nota">{fila.cuenta || 'Sin cuenta'}</span></div>
          <div className="campo">CLABE<span className="nota">{fila.clabe || 'Sin CLABE'}</span></div>
        </div> : null}
      </section> : null}
      {papel === 'delegacion' && fila.pedido === 'sin_oficio' && fila.puede_abrir ? <section className="bloque">
        <h2>Oficio</h2>
        <form onSubmit={guardar}>
          <input type="hidden" name="orden" value={fila.orden} />
          <div className="grupo" style={{ marginTop: 12 }}>
            {fila.programa === 'PSA' ? <input type="hidden" name="medio" value="cheque" /> : <label className="campo">Medio de entrega<select name="medio" defaultValue="transferencia"><option value="transferencia">Transferencia electrónica</option><option value="cheque_excepcional">Cheque excepcional</option></select></label>}
          </div>
          <p className="nota" style={{ marginTop: 12 }}>{fila.programa === 'PSA' ? 'El oficio se genera con el folio, la persona, el predio y el monto. El cheque lo emite la fiduciaria. Esta delegación lo entrega.' : 'El oficio se genera con el folio, la persona, el predio, el monto y los datos bancarios del expediente. El cheque excepcional lleva el visto bueno de la Dirección de Restauración y Fomento Forestal.'}</p>
          <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Enviando...' : 'Enviar oficio'}</button>
        </form>
      </section> : null}
      {papel === 'tecnica' && fila.pedido === 'oficio' ? <section className="bloque">
        <form onSubmit={guardar}>
          <input type="hidden" name="orden" value={fila.orden} />
          <p className="nota">{fila.destino === 'fiduciaria' ? 'Administración y Finanzas no emite este pago. El turno es a la fiduciaria.' : 'La solicitud de recurso se turna a Administración y Finanzas. El monto queda fijo.'}</p>
          <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Turnando...' : fila.destino === 'fiduciaria' ? 'Turnar a la fiduciaria' : 'Turnar a Finanzas'}</button>
        </form>
      </section> : null}
      {(papel === 'finanzas' || papel === 'fiduciaria') && fila.pedido === 'turnado' ? <section className="bloque">
        <h2>{cheque ? 'Aviso del cheque' : 'Aviso de la transferencia'}</h2>
        <form onSubmit={guardar}>
          <input type="hidden" name="orden" value={fila.orden} />
          <div className="grupo" style={{ marginTop: 12 }}>
            <label className="campo">Ministración<input readOnly value={fila.etiqueta} /></label>
            <label className="campo">Monto<input readOnly value={fila.monto ? pesosDe(fila.monto) : ''} /></label>
            <label className="campo">Fecha<input type="date" name="fecha" required /></label>
            <label className="campo">{cheque ? 'Póliza del cheque' : 'Comprobante de la transferencia'}<input type="file" name="archivo" accept="application/pdf,.pdf" required onChange={(evento) => setElegido(evento.target.files?.[0]?.name || '')} />{elegido ? <span className="nota">{elegido}</span> : <span className="nota">Sin archivo</span>}</label>
          </div>
          <p className="nota" style={{ marginTop: 12 }}>{fila.programa === 'PSA' ? 'La delegación entrega el cheque. La persona beneficiaria confirma la recepción en Avisos.' : fila.orden === 1 && !fila.etiqueta.includes('100 %') ? 'La persona beneficiaria confirma la recepción en Avisos. La ministración que sigue espera otra solicitud, después del informe final.' : 'La persona beneficiaria confirma la recepción en Avisos.'}</p>
          <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar aviso'}</button>
        </form>
      </section> : null}
      {fila.pedido === 'avisado' ? <section className="bloque">
        <div className="consulta-cabecera"><h2>Aviso</h2><span className="estado">En el expediente</span></div>
        <div className="aviso-datos">
          <p>{fila.etiqueta}</p>
          <p>{fila.monto ? pesosDe(fila.monto) : ''}</p>
          {fila.fecha_aviso ? <p>{fechaDe(fila.fecha_aviso)}</p> : null}
        </div>
        <div style={{ marginTop: 12 }}><Archivo solicitudId={fila.solicitud_id} archivoId={fila.comprobante_id} nombre={fila.comprobante_nombre || (cheque ? 'Póliza del cheque' : 'Comprobante')} onError={setError} /></div>
      </section> : null}
    </> : null}
  </Permitido>;
}
