import { Fragment, useEffect, useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { abrirDocumento, apiTramite, leerCuenta, PROGRAMAS } from './cliente';
import {
  ORDEN, renglonesPublicados, type Asiento, type Cerrada, type ComitePrograma, type Corte, type Recorrido,
} from './propuestas';
import { mensaje, useAjustes, usePropuestas } from './usePropuestas';

const CORTO: Record<string, string> = {
  CC: 'Carbono',
  PSA: 'PSAHEM',
  RHF: 'Restauración',
  PS: 'Plantaciones',
  MFS: 'Manejo',
};

const CRITERIOS: Record<string, string> = {
  CC: 'Se da preferencia, en este orden, a la plantación ya apoyada por PROBOSQUE, primero la reforestación; a quien cumplió los compromisos anteriores; al riesgo de deforestación; al cambio de uso de suelo o la tala vistos en campo; al área natural protegida; a quien no tiene otro apoyo de PROBOSQUE; a la parte alta de la cuenca, un sitio prioritario, un área de aves, la recarga o la conectividad; y a la cercanía a una zona urbana. El predio de una dependencia queda al final. Después van los grupos: mujeres y pueblos indígenas, afromexicanas, enfermedades crónico degenerativas, víctimas u ofendidas, repatriadas y mujeres cuidadoras. Los puntos de este programa no están publicados. Si dos solicitudes quedan en el mismo criterio, gana quien se registró primero.',
  PSA: 'El lugar es la suma de la tabla de 100 puntos, de mayor a menor: cobertura según la formación, apoyo del año anterior, otro pago de servicios ambientales, tala, plagas, agua, indígena o mujer, área natural protegida, riesgo de deforestación, recarga de acuífero, déficit o disponibilidad del acuífero y certificado. Si empatan los puntos, se usan en este orden el río de primer orden, la cobertura de 75 a 100 %, la presión por cambio de uso de suelo, el menor daño por incendio, tala o plaga, los grupos y el predio de una dependencia al final. Si siguen iguales, gana quien se registró primero.',
  RHF: 'Cuando el dinero no alcanza, el lugar es la fecha de registro. La preferencia escrita, para una misma fecha, es la parte alta de la cuenca, el manantial, la cobertura de 0 a 30 %, el suelo preparado, el siniestro justificado, la preservación que cumplió la superficie y tiene la mayor sobrevivencia, la modalidad uno dentro de las áreas publicadas, la mayor superficie factible y la titularidad acreditada. Después van los grupos. La evaluación de proyecto de la modalidad uno no trae tabla de puntos.',
  PS: 'Se da preferencia al suelo ya acondicionado, después a los grupos, a la plantación anterior cumplida al 100 %, al siniestro justificado y a la titularidad acreditada. El mantenimiento prefiere a quien terminó al 100 % en los tres años anteriores. El predio de una dependencia pasa a presupuesto insuficiente. Los puntos de este programa no están publicados. Si dos solicitudes quedan en el mismo criterio, gana quien se registró primero.',
  MFS: 'El lugar es la tabla de 100 puntos del concepto pedido, de mayor a menor. En estudios pesan la superficie, pedir maderable y no maderable juntos, el certificado, el primer aprovechamiento, la zona de potencial, el área natural protegida, la sobreposición, la sanción, los problemas internos, los caminos, la organización y los grupos. En certificación de manejo y en cadena de custodia cada grupo publicado suma su renglón. En mantenimiento y en servicios ecosistémicos el lugar mira si el certificado es grupal y si está vigente. El empate lo gana la fecha de registro. El grupo ya sumó en la tabla y no se vuelve a contar.',
};

function pesos(valor: number) {
  return valor.toLocaleString('es-MX', { style: 'currency', currency: 'MXN', maximumFractionDigits: 0 });
}

function etiquetaCorte(corte: Corte | null) {
  if (corte === 'beneficiario') return <span className="estado">Beneficiario</span>;
  if (corte === 'espera') return <span className="estado espera">Espera</span>;
  return <span className="estado vacio">Sin cuota</span>;
}

function TablaPrograma({ programa, recorrido, ajustes, onAjuste }: {
  programa: string;
  recorrido: Recorrido;
  ajustes: Record<number, string>;
  onAjuste?: (id: number, valor: string) => void;
}) {
  // El límite visible al entrar se conserva mientras se editan las asignaciones.
  const [topes] = useState(() => new Map(recorrido.ordenadas.map((item) => [item.fila.id, item.hectareas])));
  const conRecurso = recorrido.ordenadas.filter((item) => item.corte === 'beneficiario').length;
  const enEspera = recorrido.ordenadas.filter((item) => item.corte === 'espera').length;
  return (
    <section className="bloque">
      <div className="consulta-cabecera">
        <div>
          <h2>{PROGRAMAS[programa] || programa}</h2>
          <p className="nota">{CRITERIOS[programa]}</p>
        </div>
        <span className="estado">{pesos(recorrido.bolsa)} disponibles antes de la propuesta</span>
      </div>
      <BarraBolsa bolsa={recorrido.bolsa} queda={recorrido.queda} />
      {recorrido.pendientes ? <p className="nota" style={{ marginTop: 8 }}>{recorrido.pendientes} {recorrido.pendientes === 1 ? 'solicitud sigue' : 'solicitudes siguen'} sin los dos dictámenes y no entra a estas listas.</p> : null}
      <h3 style={{ marginTop: 16 }}>Factibles, en el orden que se recorre</h3>
      <p className="nota">{conRecurso} {conRecurso === 1 ? 'cabe' : 'caben'} en la bolsa y {enEspera} {enEspera === 1 ? 'queda' : 'quedan'} en espera. La lista propuesta ocupa {pesos(recorrido.bolsa - recorrido.queda)} de {pesos(recorrido.bolsa)}. Quedan {pesos(recorrido.queda)}. El lugar sigue los criterios de priorización de las reglas de operación. La fecha de envío separa a quienes quedan iguales. En Restauración, las reglas asignan el recurso por la fecha de registro y la preferencia se usa en el mismo día. El recorrido usa el monto completo y no propone hectáreas parciales. Si el siguiente ya no cabe, ese y los de después pasan a espera. El lugar no se arrastra.</p>
      <div className="tabla" style={{ overflowX: 'auto', marginTop: 8 }}>
        <table>
          <thead><tr><th>Lugar</th><th>Folio</th><th>Predio</th><th>Municipio</th><th>Delegación</th><th>Factores del lugar</th><th>Superficie</th><th>Monto</th><th>Lista</th></tr></thead>
          <tbody>
            {recorrido.ordenadas.map((item, indice) => (
              <tr key={item.fila.id}>
                <td>{indice + 1}</td>
                <td>{item.fila.folio || 'Sin folio'}</td>
                <td>{item.fila.nombre_predio || 'Sin predio'}</td>
                <td>{item.fila.municipio || '—'}</td>
                <td>{item.fila.delegacion || '—'}</td>
                <td>{item.factores}</td>
                <td>{item.hectareas == null ? 'Sin superficie' : `${item.hectareas.toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha`}</td>
                <td>{item.monto == null ? item.detalle : `${pesos(item.monto)}. ${item.detalle}`}</td>
                <td>{etiquetaCorte(item.corte)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {recorrido.ordenadas.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay solicitudes factibles en este programa.</p> : null}
      </div>
      {onAjuste ? (
        <>
          <h3 style={{ marginTop: 16 }}>Superficie factible</h3>
          <p className="nota">El dictamen técnico no se mueve. Lo que se puede elegir es la superficie de una solicitud factible, y solo hacia abajo, hasta el máximo que dejó el dictamen. El sistema no propone un reparto parcial para hacer caber a más solicitudes. Una superficie en cero, o debajo del mínimo pagable, no la vuelve no factible: sigue en el orden y pasa a espera, y quienes van después conservan su lugar. Subir la superficie por encima del dictamen queda bloqueado.</p>
          <div className="tabla" style={{ overflowX: 'auto', marginTop: 8 }}>
            <table>
              <thead><tr><th>Folio</th><th>Calculada en el dictamen</th><th>Ajuste</th><th>Monto resultante</th></tr></thead>
              <tbody>
                {recorrido.ordenadas.map((item) => {
                  const tope = topes.has(item.fila.id) ? topes.get(item.fila.id) : item.hectareas;
                  return (
                    <tr key={item.fila.id}>
                      <td>{item.fila.folio || 'Sin folio'}<br />{item.fila.nombre_predio || 'Sin predio'}</td>
                      <td>{tope == null ? 'Sin superficie en el dictamen' : `${tope.toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha. ${item.detalle}`}</td>
                      <td>
                        <input
                          aria-label={`Ajuste de ${item.fila.folio || item.fila.id}`}
                          value={ajustes[item.fila.id] ?? item.ajuste ?? (tope == null ? '' : String(tope))}
                          onChange={(evento) => {
                            const escrito = evento.target.value;
                            const numero = Number(escrito.replace(',', '.'));
                            if (tope != null && Number.isFinite(numero) && numero > tope) onAjuste(item.fila.id, String(tope));
                            else onAjuste(item.fila.id, escrito);
                          }}
                          style={{ width: 88 }}
                        />
                      </td>
                      <td>{item.monto == null ? 'Sin cuota' : pesos(item.monto)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {recorrido.ordenadas.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay solicitudes factibles para ajustar.</p> : null}
          </div>
        </>
      ) : null}
      <h3 style={{ marginTop: 16 }}>No factibles</h3>
      <div className="tabla" style={{ overflowX: 'auto', marginTop: 8 }}>
        <table>
          <thead><tr><th>Folio</th><th>Predio</th><th>Municipio</th><th>Motivo</th></tr></thead>
          <tbody>
            {recorrido.no_factibles.map((item) => (
              <tr key={item.fila.id}>
                <td>{item.fila.folio || 'Sin folio'}</td>
                <td>{item.fila.nombre_predio || 'Sin predio'}</td>
                <td>{item.fila.municipio || '—'}</td>
                <td><span className="estado no">{item.motivo}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
        {recorrido.no_factibles.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay solicitudes no factibles en este programa.</p> : null}
      </div>
    </section>
  );
}

function BarraBolsa({ bolsa, queda }: { bolsa: number; queda: number }) {
  const libre = bolsa > 0 ? Math.max(0, Math.min(100, (queda / bolsa) * 100)) : 0;
  return (
    <div>
      <p className="nota" style={{ marginTop: 12 }}>Quedan {pesos(queda)} de {pesos(bolsa)}.</p>
      <div className="bolsa-barra" role="meter" aria-label="Presupuesto que queda" aria-valuemin={0} aria-valuemax={bolsa} aria-valuenow={queda}>
        <span style={{ width: `${libre}%` }} />
      </div>
    </div>
  );
}

const CLAVE_ACTAS = 'probosque-actas-comite';
const CLAVE_ACTA_DATOS = 'probosque-acta-datos';
type ActaDatos = { sesion: string; acuerdo: string; fecha: string; presentes?: number; aprueban?: number; noAprueban?: number; abstenciones?: number };
type Sentido = 'aprueba' | 'no_aprueba' | 'abstencion';
type Marca = { presencia?: 'estuvo' | 'no_estuvo'; voto?: Sentido };
const CLAVE_VOTO = 'probosque-voto-comite';

function leerJson<T extends Record<string, unknown>>(clave: string, vacio: T): T {
  try {
    const texto = sessionStorage.getItem(clave);
    return texto ? { ...vacio, ...JSON.parse(texto) } : vacio;
  } catch {
    return vacio;
  }
}

function notaSesion(programa: string, comite: ComitePrograma) {
  if (comite.reglamento) return 'Esta lista la aprueba el Comité Técnico del FIPASAHEM. Los asientos se definen en el Código Financiero y el reglamento interno.';
  const vocales = programa === 'CC' ? 'Las reglas nombran ocho vocales y publican siete. ' : '';
  return `${vocales}El quórum usa los ${comite.votos.length} asientos con voto y requiere ${comite.quorum}. También tienen que estar la presidencia, la secretaría técnica y la contraloría.`;
}

function leerActa(programa: string) {
  return leerJson<Record<string, ActaDatos>>(CLAVE_ACTA_DATOS, {})[programa] || { sesion: '', acuerdo: '', fecha: '' };
}

function guardarActa(programa: string, datos: ActaDatos | null) {
  const guardado = leerJson<Record<string, ActaDatos>>(CLAVE_ACTA_DATOS, {});
  if (datos) guardado[programa] = datos;
  else delete guardado[programa];
  sessionStorage.setItem(CLAVE_ACTA_DATOS, JSON.stringify(guardado));
}

function marcaDe(valor: unknown): Marca {
  if (valor === true) return { presencia: 'estuvo' };
  if (valor === false) return { presencia: 'no_estuvo' };
  if (!valor || typeof valor !== 'object') return {};
  const marca = valor as Marca;
  const presencia = marca.presencia === 'estuvo' || marca.presencia === 'no_estuvo' ? marca.presencia : undefined;
  const voto = marca.voto === 'aprueba' || marca.voto === 'no_aprueba' || marca.voto === 'abstencion' ? marca.voto : undefined;
  return presencia === 'estuvo' ? { presencia, voto } : { presencia };
}

function leerMarcas(programa: string) {
  const crudo = leerJson<Record<string, Record<string, unknown>>>(CLAVE_VOTO, {})[programa] || {};
  return Object.fromEntries(Object.entries(crudo).map(([id, valor]) => [id, marcaDe(valor)]));
}

function cuerpoAcuse(comite: ComitePrograma, programa: string, sesion: string, acuerdo: string, fecha: string) {
  const marcas = leerMarcas(programa);
  const asientos = [...comite.votos, ...comite.voz].map((asiento) => ({
    id: asiento.id,
    presencia: marcas[asiento.id]?.presencia || '',
    voto: marcas[asiento.id]?.presencia === 'estuvo' ? marcas[asiento.id]?.voto || '' : '',
  }));
  if (comite.reglamento) asientos.push({ id: 'reglamento', presencia: marcas.reglamento?.presencia || '', voto: '' });
  return { programa, sesion, acuerdo, fecha, asientos };
}

function abrirAcuse(comite: ComitePrograma, programa: string, sesion: string, acuerdo: string, fecha: string) {
  return abrirDocumento('/comite/acuse', cuerpoAcuse(comite, programa, sesion, acuerdo, fecha));
}

function VotoSesion({ programa, comite, actualizando }: { programa: string; comite: ComitePrograma; actualizando: boolean }) {
  const [marcas, setMarcas] = useState<Record<string, Marca>>(() => leerMarcas(programa));
  const [actas, setActas] = useState<Record<string, boolean>>(() => leerJson<Record<string, boolean>>(CLAVE_ACTAS, {}));
  const [sesion, setSesion] = useState(() => leerActa(programa).sesion);
  const [acuerdo, setAcuerdo] = useState(() => leerActa(programa).acuerdo);
  const [fecha, setFecha] = useState(() => leerActa(programa).fecha);
  const quorum = comite.quorum;
  const presentes = comite.votos.filter((asiento) => marcas[asiento.id]?.presencia === 'estuvo').length;
  const aprueban = comite.votos.filter((asiento) => marcas[asiento.id]?.voto === 'aprueba').length;
  const noAprueban = comite.votos.filter((asiento) => marcas[asiento.id]?.voto === 'no_aprueba').length;
  const abstenciones = comite.votos.filter((asiento) => marcas[asiento.id]?.voto === 'abstencion').length;
  const obligados = comite.obligatorios.every((id) => marcas[id]?.presencia === 'estuvo');
  const valida = presentes >= quorum && obligados && aprueban >= quorum;
  const actaLista = Boolean(sesion.trim() && acuerdo.trim() && fecha);
  const firmada = Boolean(actas[programa]);
  const [avisoAcuse, setAvisoAcuse] = useState('');

  function guardarMarcas(siguiente: Record<string, Marca>) {
    setMarcas(siguiente);
    const guardado = leerJson<Record<string, Record<string, Marca>>>(CLAVE_VOTO, {});
    guardado[programa] = siguiente;
    sessionStorage.setItem(CLAVE_VOTO, JSON.stringify(guardado));
  }

  function ponerPresencia(id: string, presencia: Marca['presencia']) {
    const actual = marcas[id] || {};
    guardarMarcas({ ...marcas, [id]: presencia === 'estuvo' ? { ...actual, presencia } : { presencia } });
  }

  function ponerVoto(id: string, voto: Sentido) {
    if (marcas[id]?.presencia !== 'estuvo') return;
    guardarMarcas({ ...marcas, [id]: { ...marcas[id], presencia: 'estuvo', voto } });
  }

  function firmar() {
    const siguiente = { ...actas, [programa]: true };
    const datos = { sesion: sesion.trim(), acuerdo: acuerdo.trim(), fecha, presentes, aprueban, noAprueban, abstenciones };
    setActas(siguiente);
    sessionStorage.setItem(CLAVE_ACTAS, JSON.stringify(siguiente));
    guardarActa(programa, datos);
    setAvisoAcuse('');
    abrirAcuse(comite, programa, datos.sesion, datos.acuerdo, datos.fecha).catch((causa) => setAvisoAcuse(causa instanceof Error ? causa.message : 'El acta quedó firmada. El acuse no se pudo abrir.'));
  }

  function abrirOtra() {
    const siguiente = { ...actas, [programa]: false };
    setActas(siguiente);
    sessionStorage.setItem(CLAVE_ACTAS, JSON.stringify(siguiente));
    guardarActa(programa, null);
    setSesion('');
    setAcuerdo('');
    setFecha('');
  }

  function asiento(item: Asiento, conVoto: boolean) {
    const presencia = marcas[item.id]?.presencia;
    const voto = marcas[item.id]?.voto;
    return (
      <article className="asiento" key={item.id}>
        <strong>{item.nombre}{item.id === 'contraloria' ? '. Tiene que estar presente.' : item.id === 'area' ? '. Trae el cálculo y no aprueba.' : ''}</strong>
        <div className="chips">
          <label className="chip"><input type="radio" name={`presencia-${programa}-${item.id}`} checked={presencia === 'estuvo'} disabled={firmada} onChange={() => ponerPresencia(item.id, 'estuvo')} />Estuvo</label>
          <label className="chip fuera"><input type="radio" name={`presencia-${programa}-${item.id}`} checked={presencia === 'no_estuvo'} disabled={firmada} onChange={() => ponerPresencia(item.id, 'no_estuvo')} />No estuvo</label>
        </div>
        {conVoto && presencia === 'estuvo' ? (
          <div className="chips">
            <label className="chip"><input type="radio" name={`voto-${programa}-${item.id}`} checked={voto === 'aprueba'} disabled={firmada} onChange={() => ponerVoto(item.id, 'aprueba')} />Aprueba</label>
            <label className="chip contra"><input type="radio" name={`voto-${programa}-${item.id}`} checked={voto === 'no_aprueba'} disabled={firmada} onChange={() => ponerVoto(item.id, 'no_aprueba')} />No aprueba</label>
            <label className="chip abstiene"><input type="radio" name={`voto-${programa}-${item.id}`} checked={voto === 'abstencion'} disabled={firmada} onChange={() => ponerVoto(item.id, 'abstencion')} />Abstención</label>
          </div>
        ) : null}
      </article>
    );
  }

  return (
    <section className="bloque">
      <h2>Voto de la sesión de {comite.organo}</h2>
      <p className="nota">{notaSesion(programa, comite)} El acta reúne beneficiarios, espera y no factibles de este programa. Cada programa firma la suya.</p>
      {comite.reglamento ? (
        <label className="opcion" style={{ marginTop: 12 }}>
          <input type="checkbox" checked={marcas.reglamento?.presencia === 'estuvo'} disabled={firmada} onChange={(evento) => ponerPresencia('reglamento', evento.target.checked ? 'estuvo' : 'no_estuvo')} />
          El quórum del reglamento interno ya se cumplió.
        </label>
      ) : (
        <>
          <div className="cuentas">
            <span className="estado">{presentes} presentes</span>
            <span className="estado">{aprueban} aprueban</span>
            <span className="estado no">{noAprueban} no {noAprueban === 1 ? 'aprueba' : 'aprueban'}</span>
            <span className="estado espera">{abstenciones} {abstenciones === 1 ? 'abstención' : 'abstenciones'}</span>
          </div>
          <p className="nota">{presentes} de {comite.votos.length} asientos con voto estuvieron. La mitad más uno es {quorum}. La abstención y el no aprueba no suman a favor.</p>
          <div className="grupo arriba" style={{ marginTop: 14 }}>
            <div>
              <h3>Voto</h3>
              <div className="asientos">{comite.votos.map((item) => asiento(item, true))}</div>
            </div>
            <div>
              <h3>Voz, sin voto</h3>
              <div className="asientos">{comite.voz.map((item) => asiento(item, false))}</div>
            </div>
          </div>
        </>
      )}
      <div className="grupo" style={{ marginTop: 14 }}>
        <label className="campo">Número de sesión<input value={sesion} maxLength={120} disabled={Boolean(actas[programa])} onChange={(evento) => setSesion(evento.target.value)} /></label>
        <label className="campo">Número de acuerdo<input value={acuerdo} maxLength={120} disabled={Boolean(actas[programa])} onChange={(evento) => setAcuerdo(evento.target.value)} /></label>
        <label className="campo">Fecha del acta<input type="date" value={fecha} disabled={Boolean(actas[programa])} onChange={(evento) => setFecha(evento.target.value)} /></label>
      </div>
      <div className="acciones" style={{ marginTop: 16 }}>
        {actas[programa] ? actualizando ? <span className="nota">La publicación espera a que se guarden los ajustes.</span> : <Link className="btn btn-primary" to="/tramite/comite/resultados">Ver la publicación de {CORTO[programa]}</Link> : <button type="button" className="btn btn-primary" disabled={actualizando || !valida || !actaLista} onClick={firmar}>Firmar acta de {CORTO[programa]}</button>}
        {actas[programa] ? <button type="button" className="btn btn-outline" onClick={() => abrirAcuse(comite, programa, sesion.trim(), acuerdo.trim(), fecha).catch((causa) => setAvisoAcuse(causa instanceof Error ? causa.message : 'El acuse no se pudo abrir.'))}>Acuse de asistencia y votación</button> : null}
        {actas[programa] ? <button type="button" className="btn btn-outline" onClick={abrirOtra}>Abrir otra sesión</button> : null}
        {valida ? <span className="estado">Sesión válida</span> : <span className="estado espera">{!comite.reglamento && presentes >= quorum && obligados ? 'Faltan aprobaciones' : 'Sesión sin quórum'}</span>}
      </div>
      {avisoAcuse ? <p className="aviso">{avisoAcuse}</p> : null}
    </section>
  );
}

function resumenTarjeta(recorrido: Recorrido) {
  const conRecurso = recorrido.ordenadas.filter((item) => item.corte === 'beneficiario').length;
  const enEspera = recorrido.ordenadas.filter((item) => item.corte === 'espera').length;
  return `${conRecurso} con recurso, ${enEspera} en espera`;
}

export function ListasCalculadas({ ajustar, votar = false }: { ajustar: boolean; votar?: boolean }) {
  const [programa, setPrograma] = useState<string>('CC');
  const { propuestas, error, cargando, actualizar, recibida } = usePropuestas();
  const edicion = useAjustes(actualizar, recibida);
  if (!propuestas) {
    return error
      ? <p className="aviso">{error} <button type="button" onClick={actualizar}>Reintentar</button></p>
      : <p>Cargando solicitudes...</p>;
  }
  const recorrido = propuestas[programa];
  return (
    <>
      {edicion.error ? <p className="aviso">{edicion.error}</p> : null}
      {(cargando || edicion.pendientes) && !edicion.error ? <p role="status">Actualizando la propuesta...</p> : null}
      <div className="technical-tabs" role="tablist" aria-label="Programas">
        {ORDEN.map((clave) => (
          <button
            key={clave}
            type="button"
            role="tab"
            aria-selected={programa === clave}
            className={programa === clave ? 'technical-tab selected' : 'technical-tab'}
            onClick={() => setPrograma(clave)}
          >
            <strong>{pesos(propuestas[clave].bolsa)}</strong>
            <small>{CORTO[clave]}</small>
            <small>{resumenTarjeta(propuestas[clave])}</small>
          </button>
        ))}
      </div>
      <p className="nota">Cada apartado muestra el saldo disponible de Finanzas antes de aplicar la propuesta. La barra indica cuánto quedaría si se publicara.</p>
      <TablaPrograma
        key={programa}
        programa={programa}
        recorrido={recorrido}
        ajustes={edicion.ajustes}
        onAjuste={ajustar ? edicion.ajustar : undefined}
      />
      {votar ? <VotoSesion key={programa} programa={programa} comite={recorrido.comite} actualizando={edicion.pendientes || cargando} /> : null}
    </>
  );
}

export function ListasTecnica() {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== 'area_tecnica') return <Navigate to="/tramite" replace />;
  return (
    <Cascaron>
      <h1>Listas del ejercicio</h1>
      <p className="subtitle">En esta pantalla cada programa abre la lista del ejercicio, la misma que lee el comité. La superficie asignada queda en el expediente. El párrafo bajo el nombre es el orden de priorización.</p>
      <p className="subtitle"><Link to="/tramite/comision">Comisión de Verificación Técnica de PSAHEM</Link></p>
      <ListasCalculadas ajustar />
    </Cascaron>
  );
}

export function SesionComite() {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== 'comite') return <Navigate to="/tramite" replace />;
  return (
    <Cascaron>
      <h1>Sesiones del ejercicio</h1>
      <p className="subtitle">En esta pantalla cada programa abre la misma lista que preparó el área técnica. Cada puesto de la sesión queda como presente o ausente. El voto de quien estuvo es aprueba, no aprueba o abstención. Una superficie menor queda en el expediente.</p>
      <ListasCalculadas ajustar votar />
    </Cascaron>
  );
}

type ConvocatoriaLista = { id: number; titulo: string; estado: string; programas: { clave: string }[] };

export function PublicacionListas() {
  const [programa, setPrograma] = useState('CC');
  const [actas] = useState(() => leerJson<Record<string, boolean>>(CLAVE_ACTAS, {}));
  const [convocatorias, setConvocatorias] = useState<ConvocatoriaLista[]>([]);
  const [convocatoriaId, setConvocatoriaId] = useState('');
  const [publicado, setPublicado] = useState('');
  const [tipo, setTipo] = useState('asignacion_posterior');
  const [motivo, setMotivo] = useState('');
  const [audiencia, setAudiencia] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);

  useEffect(() => {
    const controlador = new AbortController();
    apiTramite<ConvocatoriaLista[]>('/convocatorias', { signal: controlador.signal })
      .then(setConvocatorias)
      .catch((causa) => { if (!controlador.signal.aborted) setError(mensaje(causa)); })
      .finally(() => { if (!controlador.signal.aborted) setCargando(false); });
    return () => controlador.abort();
  }, []);

  const opciones = convocatorias.filter((fila) => fila.estado === 'publicada' && fila.programas.some((item) => item.clave === programa));
  const elegida = opciones.some((fila) => String(fila.id) === convocatoriaId) ? convocatoriaId : (opciones[0] ? String(opciones[0].id) : '');
  const consulta = usePropuestas(elegida);
  const recorrido = consulta.propuestas?.[programa];
  const lista = consulta.listas.find((item) => item.programa === programa);
  const publicada = recorrido?.publicada || Boolean(lista && (lista.vigente || lista.beneficiarios));
  const beneficiarios = recorrido?.ordenadas.filter((item) => item.corte === 'beneficiario') ?? [];
  const espera = recorrido?.ordenadas.filter((item) => item.corte !== 'beneficiario') ?? [];
  const grupos = new Map<string, Cerrada[]>();
  beneficiarios.forEach((item) => {
    const delegacion = item.fila.delegacion || 'Sin delegación';
    grupos.set(delegacion, [...(grupos.get(delegacion) || []), item]);
  });
  const usado = beneficiarios.reduce((total, item) => total + (item.monto || 0), 0);
  const superficie = beneficiarios.reduce((total, item) => total + (item.hectareas || 0), 0);

  return (
    <>
      {error ? <p className="aviso">{error}</p> : null}
      {cargando ? <p>Cargando la publicación...</p> : (
        <>
          <div className="technical-tabs" role="tablist" aria-label="Programas">
            {ORDEN.map((clave) => (
              <button key={clave} type="button" role="tab" disabled={ocupado} aria-selected={programa === clave} className={programa === clave ? 'technical-tab selected' : 'technical-tab'} onClick={() => { setPrograma(clave); setPublicado(''); setAudiencia(false); }}>
                <strong>{CORTO[clave]}</strong>
                <small>{actas[clave] ? 'Acta firmada' : 'Sesión pendiente'}</small>
              </button>
            ))}
          </div>
          {consulta.error ? <p className="aviso">{consulta.error} <button type="button" onClick={consulta.actualizar}>Reintentar</button></p>
            : consulta.cargando ? <p>Cargando la propuesta...</p>
            : !recorrido ? <p className="nota">Este programa no tiene una convocatoria publicada.</p>
            : actas[programa] ? (
            <>
              <div className="acciones" style={{ marginTop: 16 }}>
                <button type="button" className="btn btn-outline" onClick={() => {
                  const acta = leerActa(programa);
                  abrirAcuse(recorrido.comite, programa, acta.sesion, acta.acuerdo, acta.fecha).catch((causa) => setError(causa instanceof Error ? causa.message : 'El acuse no se pudo abrir.'));
                }}>Acuse de asistencia y votación</button>
              </div>
              <section className="bloque">
                <div className="consulta-cabecera">
                  <div>
                    <h2>Beneficiarios de {PROGRAMAS[programa]}</h2>
                    <p className="nota">Delegación, folio, municipio, modalidad, superficie asignada, monto y subtotal.</p>
                  </div>
                  <span className="estado">{pesos(recorrido.bolsa)} disponibles antes de la propuesta</span>
                </div>
                <BarraBolsa bolsa={recorrido.bolsa} queda={recorrido.queda} />
                <div className="tabla" style={{ overflowX: 'auto', marginTop: 12 }}>
                  <table>
                    <thead><tr><th>Delegación</th><th>Folio</th><th>Municipio</th><th>Modalidad</th><th>Superficie asignada</th><th>Monto</th></tr></thead>
                    <tbody>
                      {[...grupos.entries()].map(([delegacion, items]) => {
                        const ha = items.reduce((total, item) => total + (item.hectareas || 0), 0);
                        const monto = items.reduce((total, item) => total + (item.monto || 0), 0);
                        return (
                          <Fragment key={delegacion}>
                            {items.map((item) => (
                              <tr key={item.fila.id}>
                                <td>{delegacion}</td>
                                <td>{item.fila.folio || 'Sin folio'}</td>
                                <td>{item.fila.municipio || '—'}</td>
                                <td>{item.modalidad}</td>
                                <td>{item.hectareas == null ? '—' : `${item.hectareas.toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha`}</td>
                                <td>{item.monto == null ? '—' : pesos(item.monto)}</td>
                              </tr>
                            ))}
                            <tr className="sub"><td>{delegacion}</td><td colSpan={3}>Subtotal</td><td>{ha.toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha</td><td>{pesos(monto)}</td></tr>
                          </Fragment>
                        );
                      })}
                      {beneficiarios.length ? <tr className="sub"><td>Estado</td><td colSpan={3}>Total</td><td>{superficie.toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha</td><td>{pesos(usado)}</td></tr> : null}
                    </tbody>
                  </table>
                  {beneficiarios.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay beneficiarios en esta lista.</p> : null}
                </div>
              </section>
              <section className="bloque">
                <h2>Espera de {PROGRAMAS[programa]}</h2>
                <div className="tabla" style={{ overflowX: 'auto', marginTop: 12 }}>
                  <table>
                    <thead><tr><th>Lugar</th><th>Folio</th><th>Municipio</th><th>Monto</th><th>Por qué quedó aquí</th></tr></thead>
                    <tbody>
                      {espera.map((item) => (
                        <tr key={item.fila.id}>
                          <td>{recorrido.ordenadas.indexOf(item) + 1}</td>
                          <td>{item.fila.folio || 'Sin folio'}</td>
                          <td>{item.fila.municipio || '—'}</td>
                          <td>{item.monto == null ? '—' : pesos(item.monto)}</td>
                          <td>{item.motivo_espera}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {espera.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay solicitudes en espera en esta convocatoria.</p> : null}
                </div>
              </section>
              <section className="bloque">
                <h2>No factibles de {PROGRAMAS[programa]}</h2>
                <div className="tabla" style={{ overflowX: 'auto', marginTop: 12 }}>
                  <table>
                    <thead><tr><th>Folio</th><th>Municipio</th><th>Motivo</th></tr></thead>
                    <tbody>
                      {recorrido.no_factibles.map((item) => (
                        <tr key={item.fila.id}>
                          <td>{item.fila.folio || 'Sin folio'}</td>
                          <td>{item.fila.municipio || '—'}</td>
                          <td><span className="estado no">{item.motivo}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {recorrido.no_factibles.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay solicitudes no factibles en esta convocatoria.</p> : null}
                </div>
              </section>
              <section className="bloque">
                <h2>Convocatoria</h2>
                <p className="nota">{publicada ? 'Ya hay una lista de este programa. Esta sesión no repite la primera: elige asignación posterior, reasignación o corrección, y un acuerdo distinto. Si el acta es la de la lista anterior, abre otra sesión.' : 'Las tres listas de este programa quedan en la convocatoria publicada. Quien solicitó lee el resultado en Avisos. Quien no cambia de lugar en una lista posterior conserva su resolución.'}</p>
                <label className="campo">Convocatoria
                  <select value={elegida} disabled={ocupado} onChange={(evento) => { setConvocatoriaId(evento.target.value); setPublicado(''); }}>
                    {opciones.map((fila) => <option key={fila.id} value={fila.id}>{fila.titulo}</option>)}
                  </select>
                </label>
                {publicada ? <label className="campo">Tipo de publicación
                  <select value={tipo} onChange={(evento) => setTipo(evento.target.value)}>
                    <option value="asignacion_posterior">Asignación posterior</option>
                    <option value="reasignacion">Reasignación</option>
                    <option value="correccion">Corrección</option>
                  </select>
                </label> : null}
                {publicada && (tipo === 'reasignacion' || tipo === 'correccion') ? <label className="campo">Motivo del acuerdo<textarea value={motivo} onChange={(evento) => setMotivo(evento.target.value)} /></label> : null}
                {publicada && tipo === 'reasignacion' && recorrido.comite.audiencia ? <label className="opcion"><input type="checkbox" checked={audiencia} onChange={(evento) => setAudiencia(evento.target.checked)} />En el expediente consta la garantía de audiencia.</label> : null}
                <button type="button" className="btn btn-primary" style={{ marginTop: 12 }} disabled={ocupado || !elegida || consulta.cargando} onClick={() => {
                  const acta = leerActa(programa);
                  setError('');
                  setOcupado(true);
                  apiTramite(`/comite/convocatorias/${elegida}/listas`, { method: 'POST', body: JSON.stringify({
                    programa,
                    tipo: publicada ? tipo : 'primera',
                    sesion: acta.sesion,
                    acuerdo: acta.acuerdo,
                    fecha: acta.fecha,
                    motivo,
                    audiencia,
                    renglones: renglonesPublicados(recorrido),
                  }) })
                    .then(() => {
                      setPublicado(opciones.find((fila) => String(fila.id) === elegida)?.titulo || 'la convocatoria');
                      consulta.actualizar();
                    })
                    .catch((causa) => setError(mensaje(causa)))
                    .finally(() => setOcupado(false));
                }}>{ocupado ? 'Publicando...' : publicada ? 'Publicar la lista de esta sesión' : 'Publicar en la convocatoria'}</button>
                {publicado ? <p className="nota">Las listas quedaron en <Link to={`/tramite/convocatorias/${elegida}`}>{publicado}</Link>. Quien cambió de lugar lee el aviso nuevo. La lista anterior sigue en la convocatoria.</p> : null}
                {recorrido.pendientes ? <p className="nota">Las solicitudes que todavía no tienen los dos dictámenes no entran a esta publicación.</p> : null}
              </section>
            </>
          ) : <p className="nota">La sesión de {CORTO[programa]} no tiene acta firmada. La publicación de beneficiarios, espera y no factibles aparece cuando el comité firma esa lista.</p>}
        </>
      )}
    </>
  );
}
