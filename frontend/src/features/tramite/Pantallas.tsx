import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { PROGRAMAS, PUESTOS, abrirArchivo, apiTramite, leerCuenta, pesosDe } from './cliente';
import { Cascaron } from './Cascaron';
import { Formato501 } from './Formato501';

type Fila = {
  id: number;
  fo_pb_501_preliminar?: { id: number; nombre: string } | null;
  programa: string;
  nombre_predio?: string;
  municipio: string;
  delegacion: string;
  estado: string;
  superficie_ha?: number | null;
  folio?: string;
  prefolio?: string;
  momento?: string;
  quien_recibio?: string;
  fecha_recepcion?: string | null;
  observaciones?: string;
  lugar_visita?: string;
  fecha_visita?: string | null;
  correccion?: string;
  fecha_limite_subsanacion?: string | null;
  revision_delegacion?: { archivo_id: number; correcto: boolean; nota: string; titulo?: string }[];
  dictamen_juridico?: string;
  dictamen_tecnico?: string;
  revision_juridica?: { archivo_id: number; correcto: boolean; nota: string; titulo?: string }[];
  resolucion?: { resultado: string; sesion: string; acuerdo: string; fecha_resolucion: string; motivo: string; observaciones: string; documento_id: number } | null;
  pide_clabe?: boolean;
  anexos?: { clave: string; titulo: string; documento_id: number | null }[];
  contrato?: { formalizado: boolean; documento_id: number; clabe?: string; compromisos: { id: number; texto: string; marcado: boolean; documento_id: number | null }[] } | null;
  entregas?: { id: number; fecha: string; tipo: string; monto: string; documento_id: number; confirmada: boolean }[];
  verificacion?: { clave: string; titulo: string; documento_id: number | null }[];
  informe?: { marca: string; correccion?: string; archivos: { clave: string; titulo: string; documento_id: number | null }[] };
  cierre?: { tipo: string; texto: string; archivos: { clave: string; titulo: string; documento_id: number | null }[] };
  quejas?: { id: number; texto: string; respuesta: string }[];
  archivos?: { id: number; clase: string; nombre: string }[];
};

function fechaDe(valor?: string | null) {
  const [anio, mes, dia] = (valor || '').slice(0, 10).split('-');
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : '—';
}

export function DetalleCorreccion({ correccion, revision, fecha }: { correccion?: string; revision?: Fila['revision_delegacion']; fecha?: string | null }) {
  const documentos = (revision || []).filter((item) => !item.correcto);
  let general = (correccion || '').trim();
  for (const item of documentos) {
    general = general.split(`${item.titulo}: ${item.nota}`).join(' ');
  }
  general = general.replace(/\s+/g, ' ').trim();
  return (
    <div className="correccion-detalle">
      {general ? (
        <div>
          <p className="correccion-etiqueta">Corrección general</p>
          <p>{general}</p>
        </div>
      ) : null}
      {documentos.length > 0 ? (
        <div>
          <p className="correccion-etiqueta">Por apartado</p>
          <ul className="correccion-lista">
            {documentos.map((item) => (
              <li key={item.archivo_id}>
                <strong>{item.titulo || 'Documento'}</strong>
                <span>{item.nota}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {!general && documentos.length === 0 ? <p>{correccion || 'La delegación pidió una corrección.'}</p> : null}
      <div>
        <p className="correccion-etiqueta">Fecha límite</p>
        <p>{fechaDe(fecha)}</p>
      </div>
    </div>
  );
}

function nombreEstado(estado: string) {
  if (estado === 'enviada') return 'Enviada';
  if (estado === 'borrador') return 'Borrador';
  if (estado === 'recibida') return 'Recibida';
  if (estado === 'subsanacion') return 'En corrección';
  if (estado === 'dictaminada_juridico') return 'Dictamen jurídico';
  if (estado === 'dictaminada_tecnico') return 'Dictamen técnico';
  if (estado === 'resuelta') return 'Resolución del comité';
  if (estado === 'formalizada') return 'Contrato formalizado';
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
      <p className="subtitle">Aquí están tus solicitudes, el prefolio, el folio y lo que la delegación escribió al recibir.</p>
      {error ? <p className="aviso">{error}</p> : null}
      <section className="tabla"><table>
        <thead><tr><th>Predio</th><th>Programa</th><th>Estado</th><th>Prefolio</th><th>Modificación / entrega</th><th>Folio</th><th>Superficie</th><th></th></tr></thead>
        <tbody>
          {filas.length === 0 ? <tr><td colSpan={8}>Todavía no hay solicitudes.</td></tr> : filas.map((fila) => {
            const acuse = (fila.archivos || []).find((archivo) => archivo.clase === 'acuse');
            const recepcionPdf = (fila.archivos || []).find((archivo) => archivo.clase === 'acuse_recepcion');
            return (
            <tr key={fila.id}>
              <td>{fila.nombre_predio || 'Sin nombre'}</td>
              <td>{PROGRAMAS[fila.programa] || fila.programa}</td>
              <td><span className="estado">{nombreEstado(fila.estado)}</span></td>
              <td>{fila.prefolio || 'Sin prefolio'}</td>
              <td>{fila.momento || '—'}</td>
              <td>{fila.folio || 'Sin folio'}</td>
              <td>{fila.superficie_ha ? `${fila.superficie_ha} ha` : '—'}</td>
              <td>
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 10 }}>
                  <Link className="btn btn-outline" to={`/tramite/solicitudes/${fila.id}`}>{fila.estado === 'borrador' ? 'Continuar' : 'Ver solicitud'}</Link>
                  {acuse ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${acuse.id}`)}>Acuse de envío</button> : null}
                  {recepcionPdf ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${recepcionPdf.id}`)}>Acuse de recepción</button> : null}
                </div>
              </td>
            </tr>
            );
          })}
        </tbody>
      </table></section>
      {filas.map((fila) => <Formato501 key={fila.id} solicitudId={fila.id} archivoInicial={fila.fo_pb_501_preliminar} />)}
      <section className="bloque">
        <h2>Recepción</h2>
        {primera?.estado === 'subsanacion' ? <DetalleCorreccion correccion={primera.correccion} revision={primera.revision_delegacion} fecha={primera.fecha_limite_subsanacion} /> : <p className="nota">{textoRecepcion(primera)}</p>}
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
      {filas.filter((fila) => fila.dictamen_tecnico).map((fila) => (
        <section className="bloque" key={`tecnico-${fila.id}`}>
          <h2>Dictamen técnico{filas.length > 1 ? ` · ${fila.nombre_predio || 'Solicitud'}` : ''}</h2>
          <p className="nota">{fila.dictamen_tecnico === 'factible' ? 'Factible.' : 'No factible.'}</p>
          {(fila.archivos || []).filter((archivo) => archivo.clase === 'dictamen_tecnico').map((archivo) => (
            <button key={archivo.id} type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${archivo.id}`)}>{archivo.nombre}</button>
          ))}
        </section>
      ))}
      {filas.filter((fila) => fila.resolucion).map((fila) => (
        <section className="bloque" key={`comite-${fila.id}`}>
          <h2>Resolución del comité{filas.length > 1 ? ` · ${fila.nombre_predio || 'Solicitud'}` : ''}</h2>
          <p className="nota">{textoResolucion(fila.resolucion?.resultado)}</p>
          <p className="nota">Folio {fila.folio || '—'}. Sesión {fila.resolucion?.sesion}. Acuerdo {fila.resolucion?.acuerdo}. {fechaDe(fila.resolucion?.fecha_resolucion)}.</p>
          <p className="nota">{fila.resolucion?.motivo}</p>
          {fila.resolucion?.documento_id ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${fila.resolucion?.documento_id}`)}>Acuerdo del comité</button> : null}
        </section>
      ))}
      {filas.filter((fila) => fila.contrato).map((fila) => (
        <section className="bloque" key={`contrato-${fila.id}`}>
          <h2>Contrato{filas.length > 1 ? ` · ${fila.nombre_predio || 'Solicitud'}` : ''}</h2>
          <p className="nota">{fila.contrato?.formalizado ? 'El contrato ya está firmado.' : 'El contrato todavía no queda formalizado.'}</p>
          <ListaCompromisos compromisos={fila.contrato?.compromisos || []} />
          {fila.contrato?.clabe ? <p>CLABE {fila.contrato.clabe}</p> : null}
          {(fila.anexos || []).filter((pieza) => pieza.documento_id).map((pieza) => <div key={pieza.clave} className="compromiso" style={{ marginTop: 12 }}>
            <p>{pieza.titulo}</p>
            <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`)}>Ver archivo</button>
          </div>)}
          {fila.contrato?.documento_id ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${fila.contrato?.documento_id}`)}>Contrato firmado</button> : null}
        </section>
      ))}
      {filas.filter((fila) => (fila.entregas || []).length > 0).map((fila) => (
        <section className="bloque" key={`entrega-${fila.id}`}>
          <h2>Entrega ya realizada{filas.length > 1 ? ` · ${fila.nombre_predio || 'Solicitud'}` : ''}</h2>
          <p className="nota">La entrega ya se hizo fuera del sistema.</p>
          <AvisosEntrega fila={fila} onCambio={(actual) => setFilas((lista) => lista.map((item) => item.id === actual.id ? actual : item))} onError={setError} />
        </section>
      ))}
      {filas.filter((fila) => (fila.verificacion || []).some((pieza) => pieza.documento_id)).map((fila) => (
        <section className="bloque" key={`verificacion-${fila.id}`}>
          <h2>Verificación{filas.length > 1 ? ` · ${fila.nombre_predio || 'Solicitud'}` : ''}</h2>
          {(fila.verificacion || []).filter((pieza) => pieza.documento_id).map((pieza) => (
            <div key={pieza.clave} className="compromiso" style={{ marginTop: 12 }}>
              <p>{pieza.titulo}</p>
              <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`)}>Ver archivo</button>
            </div>
          ))}
        </section>
      ))}
      {filas.filter((fila) => fila.contrato?.formalizado).map((fila) => (
        <InformeBeneficiario key={`informe-${fila.id}`} fila={fila} onCambio={(actual) => setFilas((lista) => lista.map((item) => item.id === actual.id ? actual : item))} onError={setError} />
      ))}
      {filas.filter((fila) => fila.cierre?.tipo).map((fila) => (
        <section className="bloque" key={`cierre-${fila.id}`}>
          <h2>Resultado del apoyo{fila.nombre_predio ? ` · ${fila.nombre_predio}` : ''}</h2>
          <p style={{ marginTop: 12 }}><span className={fila.cierre?.tipo === 'reintegro' ? 'estado espera' : 'estado'}>{textoCierre(fila.cierre?.tipo)}</span></p>
          <p>{fila.cierre?.texto}</p>
          <div className="compromisos" style={{ marginTop: 12 }}>
            {(fila.cierre?.archivos || []).filter((pieza) => pieza.documento_id).map((pieza) => <div key={pieza.clave} className="compromiso">
              <p>{pieza.titulo}</p>
              <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`)}>Descargar</button>
            </div>)}
          </div>
        </section>
      ))}
    </Cascaron>
  );
}

function textoCierre(tipo?: string) {
  if (tipo === 'terminacion') return 'Terminación';
  if (tipo === 'reintegro') return 'Reintegro';
  return 'Cierre';
}

function textoInforme(marca: string, hayArchivo: boolean) {
  if (marca === 'aprobado') return 'Aprobado';
  if (marca === 'pendiente') return 'Pendiente';
  return hayArchivo ? 'Sin aprobación' : '';
}

function InformeBeneficiario({ fila, onCambio, onError }: { fila: Fila; onCambio: (fila: Fila) => void; onError: (texto: string) => void }) {
  const [ocupado, setOcupado] = useState(false);
  const piezas = fila.informe?.archivos || [];
  const hayArchivo = piezas.some((pieza) => pieza.documento_id);
  const texto = textoInforme(fila.informe?.marca || '', hayArchivo);
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    const elegidas = piezas.filter((pieza) => {
      const archivo = datos.get(pieza.clave);
      return archivo instanceof File && archivo.name;
    });
    if (elegidas.length === 0) {
      onError('Elige el PDF del informe');
      return;
    }
    setOcupado(true);
    try {
      let actual = fila;
      for (const pieza of elegidas) {
        const cuerpo = new FormData();
        cuerpo.set('clave', pieza.clave);
        cuerpo.set('archivo', datos.get(pieza.clave) as File);
        actual = await apiTramite<Fila>(`/solicitudes/${fila.id}/informe`, { method: 'POST', body: cuerpo });
      }
      onCambio(actual);
      onError('');
      formulario.reset();
    } catch (causa) {
      onError(causa instanceof Error ? causa.message : 'No se pudo guardar el informe');
    } finally {
      setOcupado(false);
    }
  }
  if (piezas.length === 0) return null;
  return <section className="bloque">
    <h2>Informe final{fila.nombre_predio ? ` · ${fila.nombre_predio}` : ''}</h2>
    <p className="nota">En este apartado se entrega el informe. Si queda pendiente, la corrección aparece junto al archivo.</p>
    <form onSubmit={guardar}>
      <div className="opciones">
        {piezas.map((pieza) => <div key={pieza.clave} className="campo">
          <label>{pieza.titulo}<input type="file" name={pieza.clave} accept="application/pdf,.pdf" /></label>
          {pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => onError(causa instanceof Error ? causa.message : 'No se pudo abrir el archivo'))}>Ver archivo</button> : <span className="nota">Sin archivo</span>}
        </div>)}
      </div>
      {texto ? <p style={{ marginTop: 12 }}><span className={fila.informe?.marca === 'aprobado' ? 'estado' : fila.informe?.marca === 'pendiente' ? 'estado espera' : 'estado vacio'}>{texto}</span></p> : null}
      {fila.informe?.marca === 'pendiente' && (fila.informe.correccion || '').trim() ? <div className="correccion-detalle" style={{ marginTop: 12 }}>
        <p className="correccion-etiqueta">Corrección</p>
        <p>{fila.informe.correccion}</p>
      </div> : null}
      <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar informe'}</button>
    </form>
  </section>;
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
  if (fila.estado === 'subsanacion') return `Hay que corregir: ${fila.correccion || '—'}. Fecha límite: ${fechaDe(fila.fecha_limite_subsanacion)}.`;
  if (fila.folio || fila.fecha_recepcion) {
    return `Folio ${fila.folio || '—'}. Recibió ${fila.quien_recibio || '—'} el ${fechaDe(fila.fecha_recepcion)}. Revisión: ${fila.lugar_visita || 'sin lugar'}, ${fechaDe(fila.fecha_visita)}. ${fila.observaciones || 'Sin observaciones a los documentos.'} La visita no se opera.`;
  }
  return `Delegación ${fila.delegacion}. ${fila.municipio}. Todavía no hay folio.`;
}

function textoMarca(item: { marcado: boolean; documento_id: number | null }) {
  return item.marcado ? 'Marcado' : 'Sin marcar';
}

function ListaCompromisos({ compromisos }: { compromisos: { id: number; texto: string; marcado: boolean; documento_id: number | null }[] }) {
  if (compromisos.length === 0) return null;
  return (
    <div className="compromisos-bloque">
      <p className="compromisos-titulo">Compromisos</p>
      <ul className="compromisos">
        {compromisos.map((item) => (
          <li key={item.id} className="compromiso">
            <p>{item.texto}</p>
            <span className={item.marcado ? 'estado' : 'estado vacio'}>{textoMarca(item)}</span>
          </li>
        ))}
      </ul>
      <p className="nota">La marca muestra el avance. Un renglón palomeado, sin archivo, no es el cumplimiento.</p>
    </div>
  );
}

function AvisosEntrega({ fila, onCambio, onError }: { fila: Fila; onCambio: (fila: Fila) => void; onError: (texto: string) => void }) {
  async function confirmar(entregaId: number) {
    try {
      onCambio(await apiTramite<Fila>(`/entregas/${entregaId}/confirmar`, { method: 'POST' }));
      onError('');
    } catch (causa) {
      onError(causa instanceof Error ? causa.message : 'No se pudo confirmar la recepción');
    }
  }
  return <div className="compromisos-bloque">
    {(fila.entregas || []).map((item) => <div key={item.id} className="compromiso">
      <p>{fechaDe(item.fecha)}. {item.tipo}. Monto {pesosDe(item.monto)}.</p>
      <span className={item.confirmada ? 'estado' : 'estado espera'}>{item.confirmada ? 'Recepción confirmada' : 'Sin confirmar'}</span>
      <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${item.documento_id}`)}>Comprobante</button>
      {item.confirmada ? null : <button type="button" className="btn btn-primary" onClick={() => confirmar(item.id)}>Confirmar recepción</button>}
    </div>)}
  </div>;
}

function textoResolucion(resultado?: string) {
  if (resultado === 'aprobada') return 'Aprobada con asignación de recursos. La firma del contrato es en persona, en los diez días hábiles siguientes a la publicación de la lista.';
  if (resultado === 'lista_espera') return 'Aprobada sin asignación de recursos. Quedó en lista de espera.';
  if (resultado === 'no_aprobada') return 'No aprobada.';
  return 'Resolución registrada.';
}

export function AvisosSolicitante() {
  const [filas, setFilas] = useState<Fila[]>([]);

  useEffect(() => {
    apiTramite<Fila[]>('/solicitudes').then(setFilas).catch(() => setFilas([]));
  }, []);

  const recibidas = filas.filter((fila) => fila.estado === 'recibida');
  const correcciones = filas.filter((fila) => fila.estado === 'subsanacion');
  const dictamenes = filas.filter((fila) => fila.dictamen_juridico === 'procedente' || fila.dictamen_juridico === 'no_procedente');
  const resoluciones = filas.filter((fila) => fila.resolucion);
  const contratos = filas.filter((fila) => fila.contrato?.formalizado);
  const entregas = filas.filter((fila) => (fila.entregas || []).length > 0);
  return (
    <Cascaron>
      <h1>Avisos</h1>
      <p className="subtitle">En esta pantalla se leen la recepción, la corrección, el dictamen jurídico, la resolución del comité, el cierre del apoyo y la respuesta a la queja.</p>
      <ListaAvisos titulo="Recepción" vacio={recibidas.length === 0}>
        {recibidas.map((fila) => (
          <article key={`recepcion-${fila.id}`} className="aviso-interno">
            <p>Folio {fila.folio || '—'}. Recibió {fila.quien_recibio || '—'} el {fechaDe(fila.fecha_recepcion)}.</p>
            <p>Revisión del predio: {fila.lugar_visita || 'sin lugar'}, {fechaDe(fila.fecha_visita)}.</p>
            {fila.observaciones ? <p>{fila.observaciones}</p> : null}
            {(fila.archivos || []).filter((archivo) => archivo.clase === 'acuse_recepcion').map((archivo) => (
              <button key={archivo.id} type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${archivo.id}`)}>Acuse de recepción</button>
            ))}
          </article>
        ))}
      </ListaAvisos>
      <ListaAvisos titulo="Corrección" vacio={correcciones.length === 0}>
        {correcciones.map((fila) => (
          <article key={`correccion-${fila.id}`} className="aviso-interno">
            <DetalleCorreccion correccion={fila.correccion} revision={fila.revision_delegacion} fecha={fila.fecha_limite_subsanacion} />
          </article>
        ))}
      </ListaAvisos>
      <ListaAvisos titulo="Dictamen jurídico" vacio={dictamenes.length === 0}>
        {dictamenes.map((fila) => (
          <article key={`dictamen-${fila.id}`} className="aviso-interno">
            <p>{fila.nombre_predio || 'Solicitud'}. Folio {fila.folio || '—'}.</p>
            <p>{fila.dictamen_juridico === 'procedente' ? 'Procedente.' : 'No procedente.'}</p>
            {fila.dictamen_juridico === 'no_procedente' ? (fila.revision_juridica || []).filter((item) => !item.correcto).map((item) => (
              <p key={item.archivo_id}>{item.titulo || 'Apartado'}: {item.nota}</p>
            )) : null}
            {(fila.archivos || []).filter((archivo) => archivo.clase === 'fo_pb_505').map((archivo) => (
              <button key={archivo.id} type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${archivo.id}`)}>FO-PB-505</button>
            ))}
          </article>
        ))}
      </ListaAvisos>
      <ListaAvisos titulo="Resolución del comité" vacio={resoluciones.length === 0}>
        {resoluciones.map((fila) => (
          <article key={`comite-${fila.id}`} className="aviso-interno">
            <p>{fila.nombre_predio || 'Solicitud'}. Folio {fila.folio || '—'}.</p>
            <p>{textoResolucion(fila.resolucion?.resultado)}</p>
            {fila.resolucion?.motivo ? <p>{fila.resolucion.motivo}</p> : null}
            {fila.resolucion?.documento_id ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${fila.resolucion?.documento_id}`)}>Acuerdo del comité</button> : null}
          </article>
        ))}
      </ListaAvisos>
      <ListaAvisos titulo="Contrato" vacio={contratos.length === 0}>
        {contratos.map((fila) => (
          <article key={`contrato-${fila.id}`} className="aviso-interno">
            <p>{fila.nombre_predio || 'Solicitud'}. Folio {fila.folio || '—'}.</p>
            <p>El contrato ya está firmado.</p>
            <ListaCompromisos compromisos={fila.contrato?.compromisos || []} />
            {fila.contrato?.documento_id ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${fila.contrato?.documento_id}`)}>Contrato firmado</button> : null}
          </article>
        ))}
      </ListaAvisos>
      <ListaAvisos titulo="Entrega ya realizada" vacio={entregas.length === 0}>
        {entregas.map((fila) => (
          <article key={`entrega-${fila.id}`} className="aviso-interno">
            <p>{fila.nombre_predio || 'Solicitud'}. Folio {fila.folio || '—'}.</p>
            <p>La entrega ya se hizo fuera del sistema.</p>
            <AvisosEntrega fila={fila} onCambio={(actual) => setFilas((lista) => lista.map((item) => item.id === actual.id ? actual : item))} onError={() => undefined} />
          </article>
        ))}
      </ListaAvisos>
      <ListaAvisos titulo="Cierre del apoyo" vacio={filas.every((fila) => !fila.cierre?.tipo)}>
        {filas.filter((fila) => fila.cierre?.tipo).map((fila) => (
          <article key={`cierre-${fila.id}`} className="aviso-interno">
            <p><span className={fila.cierre?.tipo === 'reintegro' ? 'estado espera' : 'estado'}>{textoCierre(fila.cierre?.tipo)}</span></p>
            <p>{fila.nombre_predio || 'Solicitud'}. {PROGRAMAS[fila.programa] || fila.programa}.</p>
            <p>{fila.cierre?.texto}</p>
          </article>
        ))}
      </ListaAvisos>
      <ListaAvisos titulo="Respuesta a la queja" vacio={filas.every((fila) => !(fila.quejas || []).length)}>
        {filas.flatMap((fila) => (fila.quejas || []).map((queja) => (
          <article key={`queja-${queja.id}`} className="aviso-interno">
            <p>{fila.nombre_predio || 'Solicitud'}. {PROGRAMAS[fila.programa] || fila.programa}.</p>
            <p>{queja.texto}</p>
            {queja.respuesta ? <p>Respuesta: {queja.respuesta}</p> : <p>La respuesta aparece aquí cuando el Órgano Interno de Control la guarda.</p>}
          </article>
        )))}
      </ListaAvisos>
    </Cascaron>
  );
}

type Queja = { id: number; solicitud_id: number; nombre: string; programa: string; nombre_predio: string; texto: string; respuesta: string };

export function QuejaSolicitante() {
  const [filas, setFilas] = useState<Fila[]>([]);
  const [quejas, setQuejas] = useState<Queja[]>([]);
  const [solicitudId, setSolicitudId] = useState('');
  const [texto, setTexto] = useState('');
  const [aviso, setAviso] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const apoyos = filas.filter((fila) => fila.resolucion?.resultado === 'aprobada');

  useEffect(() => {
    apiTramite<Fila[]>('/solicitudes').then((lista) => {
      setFilas(lista);
      const aprobadas = lista.filter((fila) => fila.resolucion?.resultado === 'aprobada');
      if (aprobadas.length >= 1) setSolicitudId(String(aprobadas[0].id));
    }).catch(() => setFilas([]));
    apiTramite<Queja[]>('/quejas').then(setQuejas).catch(() => setQuejas([]));
  }, []);

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    if (!solicitudId) {
      setAviso('La queja se presenta cuando el apoyo ya está aprobado.');
      return;
    }
    if (!texto.trim()) {
      setAviso('La queja necesita un texto');
      return;
    }
    const datos = new FormData();
    datos.set('solicitud_id', solicitudId);
    datos.set('texto', texto.trim());
    setOcupado(true);
    try {
      await apiTramite<Queja>('/quejas', { method: 'POST', body: datos });
      setQuejas(await apiTramite<Queja[]>('/quejas'));
      setTexto('');
      setAviso('');
    } catch (causa) {
      setAviso(causa instanceof Error ? causa.message : 'No se pudo guardar la queja');
    } finally {
      setOcupado(false);
    }
  }

  return (
    <Cascaron>
      <h1>Queja</h1>
      <p className="subtitle">En esta pantalla se presenta la queja del apoyo y se lee la respuesta del Órgano Interno de Control.</p>
      {apoyos.length === 0 ? <p className="nota">La queja se presenta cuando el apoyo ya está aprobado.</p> : <form className="bloque" onSubmit={enviar}>
        {apoyos.length > 1 ? <label className="campo">Apoyo<select value={solicitudId} onChange={(evento) => setSolicitudId(evento.target.value)}>
          {apoyos.map((fila) => <option key={fila.id} value={fila.id}>{fila.nombre_predio || 'Solicitud'} · {PROGRAMAS[fila.programa] || fila.programa}</option>)}
        </select></label> : <p>{apoyos[0].nombre_predio || 'Solicitud'}. {PROGRAMAS[apoyos[0].programa] || apoyos[0].programa}.</p>}
        <label className="campo">Qué ocurrió<textarea value={texto} maxLength={1000} onChange={(evento) => setTexto(evento.target.value)} /></label>
        <button className="btn btn-primary" type="submit" disabled={ocupado} style={{ marginTop: 12 }}>{ocupado ? 'Guardando...' : 'Enviar queja'}</button>
        {aviso ? <p className="nota" style={{ marginTop: 12 }}>{aviso}</p> : null}
      </form>}
      <p className="nota" style={{ marginTop: 12 }}>También se puede acudir por escrito al comité, a la Contraloría o a Denuncia EDOMÉX. Esos canales no se conectan a este sistema.</p>
      {quejas.map((queja) => <article key={queja.id} className="bloque">
        <h2>{queja.nombre_predio || 'Solicitud'}</h2>
        <p>{PROGRAMAS[queja.programa] || queja.programa}.</p>
        <p>{queja.texto}</p>
        {queja.respuesta ? <div className="correccion-detalle" style={{ marginTop: 12 }}><p className="correccion-etiqueta">Respuesta</p><p>{queja.respuesta}</p></div> : <p className="nota">La respuesta aparece junto a la queja cuando el Órgano Interno de Control la guarda.</p>}
      </article>)}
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
