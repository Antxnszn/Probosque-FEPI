import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Navigate } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { apiTramite, leerCuenta } from './cliente';

type Programa = { programa: string; nombre: string; corto: string; techo: number; queda: number; bolsa_registrada: boolean; nota: string };
type Movimiento = { id: number; fecha: string; tipo: string; nombre: string; origen: string; monto: number; signo: string; queda: number };
type Lectura = { programa: string; nombre: string; techo: number; queda: number; bolsa_registrada: boolean; nota: string; programas: Programa[]; movimientos: Movimiento[] };

const TIPOS = [
  { id: 'bolsa_asignada', nombre: 'Bolsa asignada al ejercicio' },
  { id: 'aportacion', nombre: 'Aportación adicional' },
  { id: 'reintegro', nombre: 'Reintegro que vuelve a la bolsa' },
  { id: 'adecuacion', nombre: 'Adecuación del ejercicio' },
];
const ORIGENES = [
  { id: 'federacion', nombre: 'Federación' },
  { id: 'estado', nombre: 'Estado' },
  { id: 'municipio', nombre: 'Municipio' },
  { id: 'particular', nombre: 'Particular' },
];
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

function pesos(valor: number) {
  return new Intl.NumberFormat('es-MX', { style: 'currency', currency: 'MXN', maximumFractionDigits: 0 }).format(valor);
}

function fechaDe(iso: string) {
  const [anio, mes, dia] = iso.split('-');
  return `${Number(dia)} ${MESES[Number(mes) - 1]} ${anio}`;
}

function hoy() {
  const fecha = new Date();
  const mes = String(fecha.getMonth() + 1).padStart(2, '0');
  const dia = String(fecha.getDate()).padStart(2, '0');
  return `${fecha.getFullYear()}-${mes}-${dia}`;
}

function mensaje(error: unknown) {
  return error instanceof Error ? error.message : 'No se pudo completar la operación';
}

function Permitido({ children }: { children: ReactNode }) {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== 'administracion_finanzas') return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

export function PresupuestoFinanzas() {
  const [programa, setPrograma] = useState('CC');
  const [datos, setDatos] = useState<Lectura | null>(null);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  const [guardando, setGuardando] = useState(false);
  const [tipo, setTipo] = useState('bolsa_asignada');
  const [monto, setMonto] = useState('');
  const [motivo, setMotivo] = useState('');
  const [acuerdo, setAcuerdo] = useState('');
  const [origen, setOrigen] = useState('estado');

  function cargar(clave: string) {
    setCargando(true);
    setError('');
    apiTramite<Lectura>(`/finanzas/presupuesto?programa=${clave}`)
      .then((lectura) => {
        setDatos(lectura);
        setTipo(lectura.bolsa_registrada ? 'aportacion' : 'bolsa_asignada');
      })
      .catch((causa) => setError(mensaje(causa)))
      .finally(() => setCargando(false));
  }

  useEffect(() => {
    if (leerCuenta()?.puesto === 'administracion_finanzas') cargar(programa);
  }, [programa]);

  function elegir(clave: string) {
    if (clave !== programa) setPrograma(clave);
  }

  async function guardar(evento: FormEvent) {
    evento.preventDefault();
    setGuardando(true);
    setError('');
    try {
      const lectura = await apiTramite<Lectura>('/finanzas/presupuesto', {
        method: 'POST',
        body: JSON.stringify({ programa, tipo, monto, fecha: hoy(), motivo, acuerdo: tipo === 'reintegro' ? acuerdo : '', origen: tipo === 'aportacion' ? origen : '' }),
      });
      setDatos(lectura);
      setMonto('');
      setMotivo('');
      setAcuerdo('');
      setTipo(lectura.bolsa_registrada ? 'aportacion' : 'bolsa_asignada');
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setGuardando(false);
    }
  }

  const tipos = TIPOS.filter((item) => item.id !== 'bolsa_asignada' || !datos?.bolsa_registrada);
  const ancho = datos && datos.techo > 0 ? Math.max(0, Math.min(100, Math.round((datos.queda / datos.techo) * 100))) : 0;

  return <Permitido>
    <h1>Presupuesto del ejercicio</h1>
    <p className="subtitle">En esta pantalla cada programa abre su bolsa. La cifra de inicio es la suma de las listas de personas beneficiarias publicadas en 2026, hasta que queda registrada la bolsa asignada al ejercicio. Una lista publicada resta. Una aportación o un reintegro suman, una adecuación resta, y el movimiento anterior permanece.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {cargando && !datos ? <p>Cargando la bolsa...</p> : datos ? <>
      <section className="rejilla cinco">
        {datos.programas.map((item) => (
          <button key={item.programa} type="button" className={`card${item.programa === programa ? ' activo' : ''}`} onClick={() => elegir(item.programa)}>
            <h2>{item.corto}</h2>
            <p className="num">{pesos(item.queda)}</p>
            <p>{item.nota}</p>
          </button>
        ))}
      </section>
      <section className="bloque">
        <div className="fila">
          <div>
            <h2>Bolsa de {datos.nombre}</h2>
            <p className="nota">Quedan {pesos(datos.queda)} de {pesos(datos.techo)}. Las cuotas por hectárea siguen las de la convocatoria. El comité lee esta cifra.</p>
          </div>
          <span className="estado">Queda disponible</span>
        </div>
        <div className="bolsa-barra" role="meter" aria-label="Presupuesto que queda" aria-valuemin={0} aria-valuemax={datos.techo} aria-valuenow={datos.queda}><span style={{ width: `${ancho}%` }} /></div>
        <div className="tabla" style={{ marginTop: 16 }}>
          <table>
            <thead><tr><th>Fecha</th><th>Movimiento</th><th>De dónde sale</th><th>Monto</th><th>Queda</th></tr></thead>
            <tbody>
              {datos.movimientos.map((fila) => (
                <tr key={`${fila.tipo}-${fila.id}`}>
                  <td>{fechaDe(fila.fecha)}</td>
                  <td>{fila.nombre}</td>
                  <td>{fila.origen}</td>
                  <td className={fila.signo === '−' ? 'monto-menos' : fila.signo === '+' ? 'monto-mas' : ''}>{fila.signo}{pesos(fila.monto)}</td>
                  <td>{pesos(fila.queda)}</td>
                </tr>
              ))}
              <tr className="subtotal"><td colSpan={4}>Disponible</td><td>{pesos(datos.queda)}</td></tr>
            </tbody>
          </table>
        </div>
      </section>
      <form className="bloque" onSubmit={guardar}>
        <h2>Movimiento nuevo de {datos.nombre}</h2>
        <p className="nota">La bolsa asignada sustituye la cifra de inicio y conserva el renglón anterior. La aportación suma. El reintegro suma y lleva el acuerdo del comité; en PSAHEM queda en la cuenta del fideicomiso. La adecuación resta el recorte y se detiene en cero.</p>
        <div className="grupo" style={{ marginTop: 14 }}>
          <label className="campo">Tipo
            <select value={tipo} onChange={(evento) => setTipo(evento.target.value)}>
              {tipos.map((item) => <option key={item.id} value={item.id}>{item.nombre}</option>)}
            </select>
          </label>
          <label className="campo">Fecha<input value={fechaDe(hoy())} readOnly /></label>
          <label className="campo">Monto<input value={monto} onChange={(evento) => setMonto(evento.target.value)} inputMode="numeric" required /></label>
          {tipo === 'reintegro' ? <label className="campo">Acuerdo del comité<input value={acuerdo} onChange={(evento) => setAcuerdo(evento.target.value)} required /></label> : null}
          {tipo === 'aportacion' ? <label className="campo">De dónde llega
            <select value={origen} onChange={(evento) => setOrigen(evento.target.value)}>
              {ORIGENES.map((item) => <option key={item.id} value={item.id}>{item.nombre}</option>)}
            </select>
          </label> : null}
        </div>
        <label className="campo" style={{ marginTop: 14 }}>Motivo<textarea value={motivo} onChange={(evento) => setMotivo(evento.target.value)} required /></label>
        <div className="acciones" style={{ marginTop: 16 }}>
          <button className="btn btn-primary" type="submit" disabled={guardando}>{guardando ? 'Guardando...' : 'Guardar movimiento'}</button>
        </div>
      </form>
    </> : null}
  </Permitido>;
}
