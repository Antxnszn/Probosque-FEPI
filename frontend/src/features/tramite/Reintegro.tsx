import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { PROGRAMAS, apiTramite, leerCuenta } from './cliente';

const BANCOS = ['Afirme', 'Banca Mifel', 'Banco Azteca', 'Banco del Bajío', 'Banco del Bienestar', 'BanCoppel', 'Banorte', 'Banregio', 'BBVA México', 'Citibanamex', 'Compartamos', 'HSBC', 'Inbursa', 'Nu México', 'Santander', 'Scotiabank'];

export type Caso = {
  solicitud_id: number;
  folio: string;
  nombre_solicitante: string;
  nombre_predio: string;
  programa: string;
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

function rutaApi(puesto: string) {
  if (puesto === 'comite') return '/comite/reintegros';
  if (puesto === 'unidad_juridica') return '/juridica/reintegros';
  return '/finanzas/reintegros';
}

function Permitido({ puesto, children }: { puesto: string; children: ReactNode }) {
  const cuenta = leerCuenta();
  const permitido = puesto === 'finanzas' ? cuenta?.puesto === 'administracion_finanzas' : cuenta?.puesto === puesto;
  if (!cuenta || cuenta.clase !== 'personal' || !permitido) return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

function textoEstado(caso: Caso) {
  if (caso.estado === 'depositado') return 'Depósito registrado';
  if (caso.estado === 'avisado') return 'Aviso enviado';
  if (caso.estado === 'acordado') return 'Con acuerdo';
  return 'Sin acuerdo';
}

function Ficha({ caso }: { caso: Caso }) {
  return <section className="bloque">
    <p className="nota">{caso.nombre_predio || 'Sin predio'} · {PROGRAMAS[caso.programa] || caso.programa} · {caso.folio || 'Sin folio'}</p>
    <p className="nota" style={{ marginTop: 12 }}>{caso.titulo}. Monto ya ministrado {pesos(caso.monto)}.</p>
    {caso.superficie_asignada != null ? <p className="nota" style={{ marginTop: 12 }}>{caso.superficie_acreditada != null ? `Superficie acreditada ${caso.superficie_acreditada} ha de ${caso.superficie_asignada} ha${caso.porcentaje ? ` (${caso.porcentaje})` : ''}.` : `Superficie asignada ${caso.superficie_asignada} ha.`}</p> : null}
  </section>;
}

export function BandejaReintegros({ puesto, base }: { puesto: string; base: string }) {
  const [filas, setFilas] = useState<Caso[]>([]);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  useEffect(() => {
    apiTramite<Caso[]>(rutaApi(puesto)).then(setFilas).catch((causa) => setError(mensaje(causa))).finally(() => setCargando(false));
  }, [puesto]);
  const titulo = puesto === 'unidad_juridica' ? 'Casos sin depósito' : 'Reintegros';
  const texto = puesto === 'comite'
    ? 'En esta pantalla están los hallazgos de la delegación que piden el reintegro de lo ya ministrado. El acuerdo de la instancia normativa abre el aviso a la persona.'
    : puesto === 'unidad_juridica'
      ? 'En esta pantalla se consultan los avisos de reintegro que todavía no tienen depósito. La sanción y el listado de personas incumplidas los acuerda el comité.'
      : puesto === 'fiduciaria'
        ? 'En esta pantalla se registra la cuenta del fideicomiso y el depósito que ya se hizo fuera del sistema.'
        : 'En esta pantalla se registra la cuenta de PROBOSQUE y el depósito que ya se hizo fuera del sistema. Pago por Servicios Ambientales lo registra la fiduciaria.';
  return <Permitido puesto={puesto}>
    <h1>{titulo}</h1>
    <p className="subtitle">{texto}</p>
    {error ? <p className="aviso">{error}</p> : cargando ? <p>Cargando casos...</p> : <div className="tabla" style={{ overflowX: 'auto' }}><table>
      <thead><tr><th>Folio</th><th>Persona</th><th>Programa</th><th>Monto</th><th>Estado</th><th></th></tr></thead>
      <tbody>{filas.map((fila) => <tr key={fila.solicitud_id}>
        <td>{fila.folio || 'Sin folio'}</td>
        <td>{fila.nombre_solicitante}<br />{fila.nombre_predio || 'Sin predio'}</td>
        <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
        <td>{pesos(fila.monto)}</td>
        <td><span className={fila.estado === 'hallazgo' ? 'estado espera' : 'estado'}>{textoEstado(fila)}</span></td>
        <td><Link className="btn btn-outline" to={`${base}/${fila.solicitud_id}`}>Abrir</Link></td>
      </tr>)}</tbody>
    </table>{filas.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay casos en este paso.</p> : null}</div>}
  </Permitido>;
}

export function ExpedienteReintegro({ puesto, base }: { puesto: string; base: string }) {
  const { id = '' } = useParams();
  const [caso, setCaso] = useState<Caso | null>(null);
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  async function cargar() {
    setCaso(await apiTramite<Caso>(`${rutaApi(puesto)}/${id}`));
  }
  useEffect(() => { cargar().catch((causa) => setError(mensaje(causa))); }, [id, puesto]);
  async function acuerdo(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    setOcupado(true);
    try {
      setCaso(await apiTramite<Caso>(`${rutaApi(puesto)}/${id}/acuerdo`, { method: 'POST', body: new FormData(formulario) }));
      setError('');
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  async function cuenta(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    setOcupado(true);
    try {
      setCaso(await apiTramite<Caso>(`${rutaApi(puesto)}/${id}/cuenta`, { method: 'POST', body: new FormData(formulario) }));
      setError('');
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  async function deposito() {
    setOcupado(true);
    try {
      setCaso(await apiTramite<Caso>(`${rutaApi(puesto)}/${id}/deposito`, { method: 'POST' }));
      setError('');
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  if (!caso && !error) return <Permitido puesto={puesto}><p>Cargando caso...</p></Permitido>;
  return <Permitido puesto={puesto}>
    <Link className="btn btn-outline" to={base}>Volver</Link>
    <h1>{caso?.nombre_solicitante || 'Reintegro'}{caso?.folio ? ` · ${caso.folio}` : ''}</h1>
    <p className="subtitle">{puesto === 'unidad_juridica'
      ? 'En esta pantalla se consulta el aviso. El depósito, si llega, sale de esta lista. El sistema no cobra ni corre un plazo.'
      : puesto === 'comite'
        ? 'En esta pantalla se registra el acuerdo. Sin ese acuerdo no se pide el dinero. El monto que regresa puede reasignarse en el mismo ejercicio, con otro acuerdo, a un predio factible que no alcanzó presupuesto.'
        : 'En esta pantalla se guarda la cuenta de destino y, después, el depósito que ya ocurrió fuera del sistema. La fecha es el día del registro.'}</p>
    {error ? <p className="aviso">{error}</p> : null}
    {caso ? <>
      <Ficha caso={caso} />
      {puesto === 'comite' ? <section className="bloque">
        <h2>Acuerdo de la instancia normativa</h2>
        {caso.fecha_acuerdo ? <p className="nota" style={{ marginTop: 12 }}>Acuerdo {caso.acuerdo} del {fechaCorta(caso.fecha_acuerdo)}. Queda registrado una vez.</p> : <form onSubmit={acuerdo}>
          <div className="grupo" style={{ marginTop: 12 }}>
            <label className="campo">Número de acuerdo<input name="acuerdo" required maxLength={120} /></label>
            <label className="campo">Fecha<input name="fecha" type="date" required max={new Date().toISOString().slice(0, 10)} /></label>
          </div>
          <p className="nota" style={{ marginTop: 12 }}>{caso.programa === 'PSA' ? 'En Pago por Servicios Ambientales el depósito lo registra la fiduciaria en la cuenta del fideicomiso.' : 'Con el acuerdo, Administración y Finanzas avisa la cuenta de PROBOSQUE.'}</p>
          <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar acuerdo'}</button>
        </form>}
      </section> : null}
      {puesto === 'finanzas' || puesto === 'fiduciaria' ? <section className="bloque">
        <h2>{caso.programa === 'PSA' ? 'Cuenta del fideicomiso' : 'Cuenta de PROBOSQUE'}</h2>
        {caso.aviso ? <p className="nota" style={{ marginTop: 12 }}>{caso.banco}. CLABE {caso.clabe}. Aviso del {fechaCorta(caso.aviso)}.</p> : <form onSubmit={cuenta}>
          <div className="grupo" style={{ marginTop: 12 }}>
            <label className="campo">Banco<select name="banco" required defaultValue=""><option value="">Elige el banco</option>{BANCOS.map((banco) => <option key={banco} value={banco}>{banco}</option>)}</select></label>
            <label className="campo">CLABE<input name="clabe" required inputMode="numeric" minLength={18} maxLength={18} /></label>
          </div>
          <p className="nota" style={{ marginTop: 12 }}>Esta cuenta es de PROBOSQUE. La persona la lee en su expediente y deposita fuera del sistema.</p>
          <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar aviso'}</button>
        </form>}
      </section> : null}
      {puesto === 'finanzas' || puesto === 'fiduciaria' ? <section className="bloque">
        <h2>Depósito</h2>
        {!caso.aviso ? <p className="nota" style={{ marginTop: 12 }}>El depósito espera el aviso con la cuenta.</p> : caso.deposito ? <p className="nota" style={{ marginTop: 12 }}>Depósito del {fechaCorta(caso.deposito)}. El monto se suma a la bolsa del programa y el movimiento anterior se conserva.</p> : <>
          <p className="nota" style={{ marginTop: 12 }}>El monto {pesos(caso.monto)} ya se depositó fuera del sistema. Al guardarlo entra a la bolsa con el acuerdo {caso.acuerdo}.</p>
          <button type="button" className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }} onClick={deposito}>{ocupado ? 'Guardando...' : 'Guardar depósito'}</button>
        </>}
      </section> : null}
      {puesto === 'unidad_juridica' ? <section className="bloque">
        <h2>Sin depósito</h2>
        <p className="nota" style={{ marginTop: 12 }}>Aviso del {caso.aviso ? fechaCorta(caso.aviso) : ''}. Listado de personas beneficiarias incumplidas: pendiente de la sanción del comité.</p>
      </section> : null}
    </> : null}
  </Permitido>;
}
