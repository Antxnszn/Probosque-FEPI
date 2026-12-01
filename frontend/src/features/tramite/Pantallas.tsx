import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { PROGRAMAS, PUESTOS, abrirArchivo, apiTramite, leerCuenta } from './cliente';
import { Cascaron } from './Cascaron';

type Fila = {
  id: number;
  programa: string;
  nombre_predio?: string;
  municipio: string;
  delegacion: string;
  estado: string;
  superficie_ha?: number | null;
  folio?: string;
  quien_recibio?: string;
  fecha_recepcion?: string | null;
  observaciones?: string;
  lugar_visita?: string;
  fecha_visita?: string | null;
  correccion?: string;
  fecha_limite_subsanacion?: string | null;
  dictamen_juridico?: string;
  archivos?: { id: number; clase: string; nombre: string }[];
};

function fechaDe(valor?: string | null) {
  const [anio, mes, dia] = (valor || '').slice(0, 10).split('-');
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : '—';
}

function nombreEstado(estado: string) {
  if (estado === 'enviada') return 'Enviada';
  if (estado === 'borrador') return 'Borrador';
  if (estado === 'recibida') return 'Recibida';
  if (estado === 'subsanacion') return 'En corrección';
  if (estado === 'dictaminada_juridico') return 'Dictamen jurídico';
  return estado;
}

export function ExpedienteSolicitante() {
  const [filas, setFilas] = useState<Fila[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    apiTramite<Fila[]>('/solicitudes').then(setFilas).catch((causa) => setError(causa instanceof Error ? causa.message : 'No se pudo abrir el expediente'));
  }, []);

  const primera = filas[0];
  return (
    <Cascaron>
      <h1>{primera?.nombre_predio || 'Expediente'}</h1>
      <p className="subtitle">Aquí están tus solicitudes, el folio y lo que la delegación escribió al recibir.</p>
      {error ? <p className="aviso">{error}</p> : null}
      <section className="tabla"><table>
        <thead><tr><th>Predio</th><th>Programa</th><th>Estado</th><th>Folio</th><th>Superficie</th><th></th></tr></thead>
        <tbody>
          {filas.length === 0 ? <tr><td colSpan={6}>Todavía no hay solicitudes.</td></tr> : filas.map((fila) => (
            <tr key={fila.id}>
              <td>{fila.nombre_predio || 'Sin nombre'}</td>
              <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
              <td><span className="estado">{nombreEstado(fila.estado)}</span></td>
              <td>{fila.folio || 'Sin folio'}</td>
              <td>{fila.superficie_ha ? `${fila.superficie_ha} ha` : '—'}</td>
              <td><Link className="btn btn-outline" to={`/tramite/solicitudes/${fila.id}`}>{fila.estado === 'borrador' ? 'Continuar' : 'Ver solicitud'}</Link></td>
            </tr>
          ))}
        </tbody>
      </table></section>
      <section className="bloque">
        <h2>Recepción</h2>
        <p className="nota">{textoRecepcion(primera)}</p>
      </section>
      {filas.filter((fila) => fila.dictamen_juridico).map((fila) => (
        <section className="bloque" key={fila.id}>
          <h2>Dictamen jurídico{filas.length > 1 ? ` · ${fila.nombre_predio || 'Solicitud'}` : ''}</h2>
          <p className="nota">{fila.dictamen_juridico === 'procedente' ? 'Procedente' : 'No procedente'}.</p>
          {(fila.archivos || []).filter((archivo) => archivo.clase === 'fo_pb_505').map((archivo) => (
            <button key={archivo.id} type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${archivo.id}`)}>{archivo.nombre}</button>
          ))}
        </section>
      ))}
      <section className="bloque">
        <h2>Después</h2>
        <p className="nota">Resultado, contrato con metas, aviso de entrega y los documentos que subes tú y los que sube seguimiento. Quedan en este expediente.</p>
      </section>
    </Cascaron>
  );
}

function ListaAvisos({ titulo, vacio, children }: { titulo: string; vacio: boolean; children: ReactNode }) {
  return (
    <article className="card aviso-tema">
      <h2>{titulo}</h2>
      {vacio ? <p>Cuando exista, aparece en esta lista.</p> : children}
    </article>
  );
}

function textoRecepcion(fila?: Fila) {
  if (!fila) return 'Cuando envíes la solicitud, la delegación escribe aquí el lugar y la fecha de la visita. La visita no se opera.';
  if (fila.estado === 'borrador') return 'Es un borrador. Todavía no se envía y no tiene folio.';
  if (fila.estado === 'recibida') {
    return `Folio ${fila.folio || '—'}. Recibió ${fila.quien_recibio || '—'} el ${fechaDe(fila.fecha_recepcion)}. Revisión: ${fila.lugar_visita || 'sin lugar'}, ${fechaDe(fila.fecha_visita)}. ${fila.observaciones || 'Sin observaciones a los documentos.'} La visita no se opera.`;
  }
  if (fila.estado === 'subsanacion') return `Hay que corregir: ${fila.correccion || '—'}. Fecha límite: ${fechaDe(fila.fecha_limite_subsanacion)}.`;
  return `Delegación ${fila.delegacion}. ${fila.municipio}. Todavía no hay folio.`;
}

export function AvisosSolicitante() {
  const [filas, setFilas] = useState<Fila[]>([]);

  useEffect(() => {
    apiTramite<Fila[]>('/solicitudes').then(setFilas).catch(() => setFilas([]));
  }, []);

  const recibidas = filas.filter((fila) => fila.estado === 'recibida');
  const correcciones = filas.filter((fila) => fila.estado === 'subsanacion');
  return (
    <Cascaron>
      <h1>Avisos</h1>
      <p className="subtitle">En esta pantalla se leen la recepción, la corrección y los avisos que vengan después.</p>
      <ListaAvisos titulo="Recepción" vacio={recibidas.length === 0}>
        {recibidas.map((fila) => (
          <article key={`recepcion-${fila.id}`} className="aviso-interno">
            <p>Folio {fila.folio || '—'}. Recibió {fila.quien_recibio || '—'} el {fechaDe(fila.fecha_recepcion)}.</p>
            <p>Revisión del predio: {fila.lugar_visita || 'sin lugar'}, {fechaDe(fila.fecha_visita)}.</p>
            {fila.observaciones ? <p>{fila.observaciones}</p> : null}
          </article>
        ))}
      </ListaAvisos>
      <ListaAvisos titulo="Corrección" vacio={correcciones.length === 0}>
        {correcciones.map((fila) => (
          <article key={`correccion-${fila.id}`} className="aviso-interno">
            <p>{fila.correccion || 'La delegación pidió una corrección.'}</p>
            <p>Fecha límite: {fechaDe(fila.fecha_limite_subsanacion)}</p>
          </article>
        ))}
      </ListaAvisos>
      {['Visita de revisión', 'Resultado del comité', 'Contrato por firmar', 'Entrega ya realizada', 'Informe y cierre', 'Respuesta a la queja']
        .filter((nombre) => nombre !== 'Visita de revisión' || recibidas.length === 0)
        .map((nombre) => (
        <article key={nombre} className="card aviso-tema">
          <h2>{nombre}</h2>
          <p>Cuando exista, aparece en esta lista.</p>
        </article>
      ))}
    </Cascaron>
  );
}

export function QuejaSolicitante() {
  const [texto, setTexto] = useState('');
  const [aviso, setAviso] = useState('');

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    if (!texto.trim()) {
      setAviso('Escribe qué ocurrió.');
      return;
    }
    setAviso('La queja se lee en el sistema. El registro de quejas todavía no está publicado en esta puerta.');
  }

  return (
    <Cascaron>
      <h1>Queja</h1>
      <p className="subtitle">Escribes qué ocurrió. La queja se lee dentro del sistema.</p>
      <form className="bloque" onSubmit={enviar}>
        <label className="campo">Qué ocurrió
          <textarea value={texto} onChange={(evento) => setTexto(evento.target.value)} placeholder="La lee el Órgano de Control dentro del sistema." />
        </label>
        <button className="btn btn-primary" type="submit" style={{ marginTop: 12 }}>Enviar queja</button>
        {aviso ? <p className="nota" style={{ marginTop: 12 }}>{aviso}</p> : null}
        <p className="nota" style={{ marginTop: 12 }}>También puedes acudir por escrito al comité, a la Contraloría o a Denuncia EDOMÉX. Esos canales no se conectan a este sistema.</p>
      </form>
    </Cascaron>
  );
}

export function ResultadosConvocatoria() {
  return (
    <Cascaron>
      <h1>Resultados</h1>
      <p className="subtitle">En esta pantalla se consulta el resultado que publica el comité.</p>
      <section className="bloque">
        <p className="nota">El resultado queda publicado junto con la convocatoria.</p>
        <Link className="btn btn-outline" to="/tramite/convocatorias" style={{ marginTop: 12 }}>Ver convocatorias</Link>
      </section>
    </Cascaron>
  );
}

export function NuevaCuenta() {
  const cuenta = leerCuenta();
  const [delegaciones, setDelegaciones] = useState<string[]>([]);
  const [error, setError] = useState('');
  const [aviso, setAviso] = useState('');

  useEffect(() => {
    apiTramite<string[]>('/delegaciones').then(setDelegaciones).catch(() => setDelegaciones([]));
  }, []);

  async function crear(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setError('');
    const formulario = evento.currentTarget;
    const datos = Object.fromEntries(new FormData(formulario).entries());
    try {
      await apiTramite('/cuentas', { method: 'POST', body: JSON.stringify(datos) });
      formulario.reset();
      setAviso('La cuenta quedó creada.');
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo crear la cuenta');
    }
  }

  if (!cuenta || cuenta.puesto !== 'super_admin') {
    return <Cascaron><p className="nota">Esta cuenta no administra las cuentas del personal.</p></Cascaron>;
  }

  return (
    <Cascaron>
      <Link className="btn btn-outline" to="/tramite">Volver</Link>
      <h1>Nueva cuenta</h1>
      <p className="subtitle">Das de alta a una persona del personal y le asignas su puesto.</p>
      <form className="bloque" onSubmit={crear}>
        <div className="grupo">
          <label className="campo">Nombre<input name="nombre" required /></label>
          <label className="campo">Correo<input name="correo" type="email" required placeholder="se guarda, no se envía" /></label>
          <label className="campo">Contraseña<input name="password" type="password" required minLength={8} placeholder="Al menos 8 caracteres" /></label>
          <label className="campo">Puesto
            <select name="puesto" defaultValue="convocatorias">
              {PUESTOS.map((puesto) => <option key={puesto.id} value={puesto.id}>{puesto.nombre}</option>)}
            </select>
          </label>
          <label className="campo">Delegación, si el puesto es delegación
            <select name="delegacion" defaultValue="">
              <option value="">Sin delegación</option>
              {delegaciones.map((nombre) => <option key={nombre} value={nombre}>{nombre}</option>)}
            </select>
          </label>
        </div>
        {error ? <p className="aviso">{error}</p> : null}
        {aviso ? <p className="nota">{aviso}</p> : null}
        <button className="btn btn-primary" type="submit" style={{ marginTop: 14 }}>Crear cuenta</button>
      </form>
    </Cascaron>
  );
}
