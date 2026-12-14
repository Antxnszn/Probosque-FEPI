import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { abrirArchivo, apiTramite, leerCuenta, pesosDe, PROGRAMAS } from './cliente';
import type { Solicitud } from './Solicitudes';

type Entrega = { id: number; fecha: string; tipo: string; monto: string; documento_id: number; confirmada: boolean };
type Pago = { documento_id: number | null; nombre: string; titulo: string; monto: string | null; porcentaje: number | null; monto_inicial: string | null; texto: string };
type Expediente = Solicitud & { nombre_solicitante: string; entregas?: Entrega[]; pago?: Pago };
const mensaje = (error: unknown) => error instanceof Error ? error.message : 'No se pudo completar la operación';

function Permitido({ puesto, children }: { puesto: string; children: ReactNode }) {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== puesto) return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

function fechaDe(valor: string) {
  const [anio, mes, dia] = valor.slice(0, 10).split('-');
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : valor;
}

export function BandejaEntregasFinanzas() {
  return <Bandeja puesto="administracion_finanzas" ruta="/finanzas/entregas" destino="/tramite/finanzas/entregas" titulo="Entregas" texto="En esta pantalla están las personas cuyo contrato de adhesión ya está en el expediente. Cada renglón muestra el primer pago de la lista y el aviso de una entrega ya realizada." nota="Pago por Servicios Ambientales lo avisa la fiduciaria. Navidad no tiene entrega en dinero." vacio="No hay contratos de adhesión en esta sección." />;
}

export function BandejaEntregasFiduciaria() {
  return <Bandeja puesto="fiduciaria" ruta="/fiduciaria/entregas" destino="/tramite/fiduciaria" titulo="Entregas de PSAHEM" texto="En esta pantalla están los contratos de Pago por Servicios Ambientales a los que se les deja el aviso del cheque." nota="El aviso no se enlaza al fideicomiso ni a un banco." vacio="No hay contratos de Pago por Servicios Ambientales en esta sección." />;
}

function Bandeja({ puesto, ruta, destino, titulo, texto, nota, vacio }: { puesto: string; ruta: string; destino: string; titulo: string; texto: string; nota: string; vacio: string }) {
  const [filas, setFilas] = useState<Expediente[]>([]);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  useEffect(() => {
    if (leerCuenta()?.puesto === puesto) apiTramite<Expediente[]>(ruta).then(setFilas).catch((causa) => setError(mensaje(causa))).finally(() => setCargando(false));
  }, [puesto, ruta]);
  return <Permitido puesto={puesto}>
    <h1>{titulo}</h1>
    <p className="subtitle">{texto}</p>
    {error ? <p className="aviso">{error}</p> : cargando ? <p>Cargando entregas...</p> : <div className="tabla" style={{ overflowX: 'auto' }}><table><thead><tr><th>Folio</th><th>Solicitante y predio</th><th>Programa</th><th>Primer pago</th><th>Aviso</th><th></th></tr></thead><tbody>
      {filas.map((fila) => <tr key={fila.id}><td>{fila.folio || 'Sin folio'}</td><td>{fila.nombre_solicitante}<br />{fila.nombre_predio || 'Sin predio'}</td><td>{PROGRAMAS[fila.programa] || fila.programa}</td><td>{fila.pago?.monto_inicial ? pesosDe(fila.pago.monto_inicial) : 'Sin monto'}</td><td>{fila.entregas?.length ? 'Con aviso' : 'Sin aviso'}</td><td><Link className="btn btn-outline" style={{ margin: '8px 0' }} to={`${destino}/${fila.id}`}>Abrir</Link></td></tr>)}
    </tbody></table>{filas.length === 0 ? <p className="nota" style={{ padding: 16 }}>{vacio}</p> : null}</div>}
    <p className="nota" style={{ marginTop: 12 }}>{nota}</p>
  </Permitido>;
}

export function EntregaFinanzas() {
  return <Detalle puesto="administracion_finanzas" ruta="/finanzas/entregas" volver="/tramite/finanzas/entregas" texto="En esta pantalla están el contrato de adhesión, el monto de la lista publicada y el aviso de una entrega ya realizada. La ministración que sigue al informe se registra con otro aviso." />;
}

export function EntregaFiduciaria() {
  return <Detalle puesto="fiduciaria" ruta="/fiduciaria/entregas" volver="/tramite/fiduciaria" texto="En esta pantalla se guarda el aviso del cheque nominativo de una entrega ya realizada." nota="Setenta por ciento, con tres meses para cobrarse. El aviso no se enlaza al fideicomiso ni a un banco. La persona beneficiaria confirma la recepción en Avisos." />;
}

function cifraDe(valor: string) {
  const limpio = valor.replace(/[^\d.]/g, '');
  const [entero, ...resto] = limpio.split('.');
  const miles = entero.replace(/^0+(?=\d)/, '').slice(0, 12);
  return resto.length ? `${miles || '0'}.${resto.join('').slice(0, 2)}` : miles;
}

function CampoMonto() {
  const [cifra, setCifra] = useState('');
  const [enfocado, setEnfocado] = useState(false);
  const visible = !cifra || enfocado ? cifra : new Intl.NumberFormat('es-MX', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(cifra));
  return <label className="campo">Monto<span className="monto"><b>$</b><input name="monto" inputMode="decimal" autoComplete="off" required value={visible} onFocus={() => setEnfocado(true)} onBlur={() => setEnfocado(false)} onChange={(evento) => setCifra(cifraDe(evento.target.value))} /></span></label>;
}

function Detalle({ puesto, ruta, volver, texto, nota }: { puesto: string; ruta: string; volver: string; texto: string; nota?: string }) {
  const { id = '' } = useParams();
  const [fila, setFila] = useState<Expediente | null>(null);
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  useEffect(() => {
    apiTramite<Expediente>(`${ruta}/${id}`).then(setFila).catch((causa) => setError(mensaje(causa)));
  }, [id, ruta]);
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    setOcupado(true);
    try {
      setFila(await apiTramite<Expediente>(`${ruta}/${id}`, { method: 'POST', body: datos }));
      setError('');
      formulario.reset();
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  if (!fila && !error) return <Permitido puesto={puesto}><p>Cargando entrega...</p></Permitido>;
  return <Permitido puesto={puesto}>
    <Link className="btn btn-outline" to={volver}>Volver</Link>
    <h1>{fila?.nombre_solicitante || 'Entrega'}</h1>
    <p className="subtitle">{texto}</p>
    {error ? <p className="aviso">{error}</p> : null}
    {fila ? <>
      <p className="nota">{fila.nombre_predio || 'Sin predio'} · {PROGRAMAS[fila.programa] || fila.programa} · {fila.folio || 'Sin folio'}. La entrega ya se hizo fuera del sistema.</p>
      {fila.pago ? <section className="bloque">
        <h2>{fila.pago.titulo || 'Contrato de adhesión'}</h2>
        {fila.pago.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${fila.pago?.documento_id}`).catch((causa) => setError(mensaje(causa)))}>{fila.pago.nombre || 'Ver contrato'}</button> : <p className="nota">Sin archivo</p>}
        {fila.pago.texto ? <p className="nota" style={{ marginTop: 12 }}>{fila.pago.texto}</p> : null}
        <div className="aviso-datos" style={{ marginTop: 12 }}>
          <p>{fila.pago.monto ? `Monto de la lista ${pesosDe(fila.pago.monto)}` : 'La lista no trae monto para esta solicitud.'}</p>
          {fila.pago.monto_inicial ? <p>Primer pago {pesosDe(fila.pago.monto_inicial)}</p> : null}
        </div>
      </section> : null}
      {(fila.entregas || []).map((item, indice) => <section className="bloque" key={item.id}>
        <div className="consulta-cabecera">
          <h2>Aviso {indice + 1}</h2>
          <span className={item.confirmada ? 'estado' : 'estado espera'}>{item.confirmada ? 'Recepción confirmada' : 'Sin confirmar'}</span>
        </div>
        <div className="aviso-datos">
          <p>{fechaDe(item.fecha)}</p>
          <p>{item.tipo}</p>
          <p>Monto {pesosDe(item.monto)}</p>
        </div>
        <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${item.documento_id}`).catch((causa) => setError(mensaje(causa)))}>Comprobante</button>
      </section>)}
      <section className="bloque">
        <h2>{fila.entregas?.length ? 'Nuevo aviso' : 'Aviso'}</h2>
        <form onSubmit={guardar}>
          <div className="grupo">
            <label className="campo">Fecha<input type="date" name="fecha" required /></label>
            <label className="campo">Concepto<input name="tipo" required /></label>
            <CampoMonto key={fila.entregas?.length || 0} />
            <label className="campo">Comprobante<input type="file" name="archivo" accept="application/pdf,.pdf" required /></label>
          </div>
          {nota ? <p className="nota" style={{ marginTop: 12 }}>{nota}</p> : null}
          <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 18 }}>{ocupado ? 'Guardando...' : 'Guardar aviso'}</button>
        </form>
      </section>
    </> : null}
  </Permitido>;
}
