import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Navigate } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { apiTramite, leerCuenta } from './cliente';

type Asiento = { id: string; nombre: string };
type Integracion = { programa: string; asientos: Asiento[]; fundamento: string; nota: string };
type Irregularidad = { descripcion: string; fundamento: string };
type Acta = {
  id: number;
  solicitud_id: number;
  programa: string;
  visita: string;
  acuerdo: string;
  fecha: string;
  puntaje: number;
  aval: boolean;
  integrantes: Asiento[];
  anexo: Record<string, string>;
  observaciones: string;
  irregularidades: Irregularidad[];
  referencia_documental: string;
  emisor: string;
  version: number;
  vigente: boolean;
  revertido: boolean;
};
type Expediente = {
  id: number;
  programa: string;
  estado: string;
  dictamen_juridico: string;
  dictamen_tecnico: string;
  dictamen_superficie?: { puntuacion?: number | string | null } | null;
};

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
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== 'area_tecnica') return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

function Ficha({ expediente }: { expediente: Expediente }) {
  return <section className="bloque">
    <p className="nota">Solicitud {expediente.id} · {expediente.programa} · {expediente.estado}</p>
    <p className="nota" style={{ marginTop: 12 }}>Dictamen jurídico: {expediente.dictamen_juridico || 'sin dictamen'}. Dictamen técnico: {expediente.dictamen_tecnico || 'sin dictamen'}.</p>
    {expediente.programa !== 'PSA' ? <p className="aviso">La Comisión de Verificación Técnica solo corresponde a PSAHEM.</p> : null}
  </section>;
}

export function ComisionPSAHEM() {
  const [integracion, setIntegracion] = useState<Integracion | null>(null);
  const [solicitudId, setSolicitudId] = useState('');
  const [expediente, setExpediente] = useState<Expediente | null>(null);
  const [error, setError] = useState('');
  const [aviso, setAviso] = useState<Acta | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [visita, setVisita] = useState('');
  const [acuerdo, setAcuerdo] = useState('');
  const [fecha, setFecha] = useState(hoy());
  const [puntaje, setPuntaje] = useState('');
  const [puntajeTecnico, setPuntajeTecnico] = useState('');
  const [aval, setAval] = useState(true);
  const [emisor, setEmisor] = useState('');
  const [referencia, setReferencia] = useState('');
  const [observaciones, setObservaciones] = useState('');
  const [asistentes, setAsistentes] = useState<Record<string, string>>({});
  const [anexo, setAnexo] = useState([{ clave: '', valor: '' }]);
  const [irregularidades, setIrregularidades] = useState<Irregularidad[]>([]);

  useEffect(() => {
    apiTramite<Integracion>('/comision/integracion')
      .then(setIntegracion)
      .catch((causa) => setError(mensaje(causa)));
  }, []);

  function consultar(evento: FormEvent) {
    evento.preventDefault();
    setError('');
    setExpediente(null);
    const id = Number(solicitudId);
    if (!Number.isInteger(id) || id <= 0) {
      setError('Escribe el número de solicitud');
      return;
    }
    apiTramite<Expediente>(`/solicitudes/${id}`)
      .then((fila) => {
        setExpediente(fila);
        const tecnico = fila.dictamen_superficie?.puntuacion;
        setPuntajeTecnico(tecnico == null ? '' : String(tecnico));
        if (puntaje === '' && tecnico != null) setPuntaje(String(tecnico));
      })
      .catch((causa) => setError(mensaje(causa)));
  }

  async function guardar(evento: FormEvent) {
    evento.preventDefault();
    if (!expediente) return;
    setGuardando(true);
    setError('');
    setAviso(null);
    try {
      const acta = await apiTramite<Acta>('/comision/verificaciones', {
        method: 'POST',
        body: JSON.stringify({
          contexto: {
            solicitud_id: expediente.id,
            programa: expediente.programa,
            visita,
            acuerdo,
            fecha,
            puntaje,
            aval,
            integrantes: Object.entries(asistentes)
              .filter(([, nombre]) => nombre.trim())
              .map(([asiento, nombre]) => ({ asiento, nombre })),
            anexo: Object.fromEntries(anexo.filter((fila) => fila.clave.trim() && fila.valor.trim()).map((fila) => [fila.clave, fila.valor])),
            observaciones,
            irregularidades: irregularidades.filter((fila) => fila.descripcion.trim()),
            referencia_documental: referencia,
            emisor,
            estado: expediente.estado,
            juridico: expediente.dictamen_juridico,
            tecnico: expediente.dictamen_tecnico,
            puntaje_tecnico: puntajeTecnico === '' ? null : puntajeTecnico,
          },
          version: 0,
        }),
      });
      setAviso(acta);
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setGuardando(false);
    }
  }

  return <Permitido>
    <section className="bloque">
      <h2 className="subtitle">Comisión de Verificación Técnica de PSAHEM</h2>
      {integracion ? <>
        <p className="nota">{integracion.fundamento}.</p>
        <p className="nota" style={{ marginTop: 8 }}>{integracion.nota}</p>
        <p className="nota" style={{ marginTop: 8 }}>Integración: {integracion.asientos.map((asiento) => asiento.nombre).join(', ')}.</p>
      </> : null}
      <form onSubmit={consultar} className="field-row">
        <div className="campo">
          <label htmlFor="solicitud-comision">Solicitud PSAHEM</label>
          <input id="solicitud-comision" value={solicitudId} onChange={(evento) => setSolicitudId(evento.target.value)} inputMode="numeric" />
        </div>
        <button className="btn btn-outline" type="submit">Consultar</button>
      </form>
      {expediente ? <Ficha expediente={expediente} /> : null}
      {error ? <p className="aviso" role="alert">{error}</p> : null}
    </section>

    {expediente && expediente.programa === 'PSA' ? <section className="bloque">
      <h2 className="subtitle">Verificación de campo</h2>
      <form onSubmit={guardar}>
        <div className="rejilla">
          <div className="campo">
            <label htmlFor="visita-comision">Visita</label>
            <input id="visita-comision" value={visita} onChange={(evento) => setVisita(evento.target.value)} required />
          </div>
          <div className="campo">
            <label htmlFor="acuerdo-comision">Acuerdo</label>
            <input id="acuerdo-comision" value={acuerdo} onChange={(evento) => setAcuerdo(evento.target.value)} required />
          </div>
          <div className="campo">
            <label htmlFor="fecha-comision">Fecha</label>
            <input id="fecha-comision" type="date" value={fecha} onChange={(evento) => setFecha(evento.target.value)} required />
          </div>
          <div className="campo">
            <label htmlFor="puntaje-comision">Puntaje</label>
            <input id="puntaje-comision" value={puntaje} onChange={(evento) => setPuntaje(evento.target.value)} inputMode="numeric" required />
          </div>
          <div className="campo">
            <label htmlFor="puntaje-tecnico">Puntaje del dictamen técnico</label>
            <input id="puntaje-tecnico" value={puntajeTecnico} onChange={(evento) => setPuntajeTecnico(evento.target.value)} inputMode="numeric" />
          </div>
          <div className="campo">
            <label htmlFor="aval-comision">¿Avala el puntaje?</label>
            <select id="aval-comision" value={aval ? 'si' : 'no'} onChange={(evento) => setAval(evento.target.value === 'si')}>
              <option value="si">Sí</option>
              <option value="no">No</option>
            </select>
          </div>
          <div className="campo">
            <label htmlFor="emisor-comision">Quien registra</label>
            <input id="emisor-comision" value={emisor} onChange={(evento) => setEmisor(evento.target.value)} />
          </div>
          <div className="campo">
            <label htmlFor="referencia-comision">Referencia documental</label>
            <input id="referencia-comision" value={referencia} onChange={(evento) => setReferencia(evento.target.value)} />
          </div>
        </div>

        <h3 className="subtitle">Asistentes</h3>
        <div className="rejilla">
          {(integracion?.asientos || []).map((asiento) => <div className="campo" key={asiento.id}>
            <label htmlFor={`asistente-${asiento.id}`}>{asiento.nombre}</label>
            <input id={`asistente-${asiento.id}`} value={asistentes[asiento.id] || ''}
              onChange={(evento) => setAsistentes({ ...asistentes, [asiento.id]: evento.target.value })} />
          </div>)}
        </div>

        <h3 className="subtitle">Anexo Técnico verificado</h3>
        {anexo.map((fila, indice) => <div className="field-row" key={`anexo-${indice}`}>
          <div className="campo">
            <input placeholder="Campo" value={fila.clave}
              onChange={(evento) => setAnexo(anexo.map((item, i) => i === indice ? { ...item, clave: evento.target.value } : item))} />
          </div>
          <div className="campo">
            <input placeholder="Valor verificado" value={fila.valor}
              onChange={(evento) => setAnexo(anexo.map((item, i) => i === indice ? { ...item, valor: evento.target.value } : item))} />
          </div>
        </div>)}
        <button className="btn btn-outline" type="button" onClick={() => setAnexo([...anexo, { clave: '', valor: '' }])}>Agregar campo</button>

        <h3 className="subtitle">Irregularidades</h3>
        {irregularidades.map((fila, indice) => <div className="field-row" key={`irregularidad-${indice}`}>
          <div className="campo">
            <input placeholder="Descripción" value={fila.descripcion}
              onChange={(evento) => setIrregularidades(irregularidades.map((item, i) => i === indice ? { ...item, descripcion: evento.target.value } : item))} />
          </div>
          <div className="campo">
            <input placeholder="Fundamento" value={fila.fundamento}
              onChange={(evento) => setIrregularidades(irregularidades.map((item, i) => i === indice ? { ...item, fundamento: evento.target.value } : item))} />
          </div>
        </div>)}
        <button className="btn btn-outline" type="button"
          onClick={() => setIrregularidades([...irregularidades, { descripcion: '', fundamento: '' }])}>Agregar irregularidad</button>

        <div className="campo">
          <label htmlFor="observaciones-comision">Observaciones</label>
          <textarea id="observaciones-comision" value={observaciones} onChange={(evento) => setObservaciones(evento.target.value)} rows={4} />
        </div>
        <button className="btn btn-primary" type="submit" disabled={guardando}>{guardando ? 'Guardando…' : 'Registrar verificación'}</button>
      </form>
      {aviso ? <section className="bloque">
        <h3 className="subtitle">Verificación registrada</h3>
        <p className="nota">Acta {aviso.id} · versión {aviso.version} · visita {aviso.visita} · acuerdo {aviso.acuerdo}.</p>
        <p className="nota" style={{ marginTop: 8 }}>{aviso.aval ? `Avala el puntaje ${aviso.puntaje}.` : `No avala. ${aviso.observaciones}`}</p>
        {aviso.irregularidades.length > 0 ? <p className="aviso">Irregularidades informadas al Comité Técnico: {aviso.irregularidades.length}.</p> : null}
      </section> : null}
    </section> : null}
  </Permitido>;
}
