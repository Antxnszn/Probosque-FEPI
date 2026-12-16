import { useEffect, useState, type FormEvent } from 'react';
import { Link, Navigate } from 'react-router-dom';
import {
  PROGRAMAS,
  PUESTOS,
  apiTramite,
  guardarCuenta,
  leerCuenta,
  type CuentaTramite,
} from './cliente';
import { ListaPublica } from './Convocatorias';
import { TablaConvocatoriasAuditoria, TablaSolicitudes, type Solicitud } from './Solicitudes';
import { Cascaron, accion, secundario } from './Cascaron';

const celda = 'w-full min-w-40 rounded-lg border border-[#D3D9E1] bg-white px-3 py-2 text-sm text-[#111827]';
const POR_PAGINA = 5;

type Personal = {
  id: number;
  nombre: string;
  correo: string;
  puesto: string | null;
  delegacion: string | null;
  activo: boolean;
};

function mensajeDe(error: unknown) {
  return error instanceof Error ? error.message : 'No se pudo completar la operación';
}

export function PuertaCuentas() {
  const [cuenta, setCuenta] = useState<CuentaTramite | null>(leerCuenta());
  const [vista, setVista] = useState<'puerta' | 'solicitante' | 'personal' | 'arranque'>('puerta');
  const [alta, setAlta] = useState(true);
  const [haySuper, setHaySuper] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    apiTramite<{ hay_super_admin: boolean }>('/arranque')
      .then((cuerpo) => setHaySuper(cuerpo.hay_super_admin))
      .catch(() => setHaySuper(true));
  }, []);

  function entrar(siguiente: CuentaTramite) {
    guardarCuenta(siguiente);
    setCuenta(siguiente);
    setError('');
  }

  return (
    <Cascaron publico={!cuenta}>
        {cuenta ? (
          <Sesion cuenta={cuenta} />
        ) : vista === 'puerta' ? (
          <>
            <h1>Elige cómo entras</h1>
            <p className="subtitle">Entras como quien solicita el apoyo o como personal de PROBOSQUE.</p>
            <div className="rejilla">
              <button type="button" className="card" onClick={() => { setVista('solicitante'); setAlta(true); setError(''); }}>
                <h2>Soy solicitante</h2>
                <p>Creo mi cuenta con nombre, correo y contraseña de al menos ocho caracteres. Solo veo mi expediente.</p>
              </button>
              <button type="button" className="card" onClick={() => { setVista('personal'); setError(''); }}>
                <h2>Soy personal</h2>
                <p>Entro con la cuenta que me dio la cuenta de arranque. El puesto no se elige aquí.</p>
              </button>
              {!haySuper ? (
                <button type="button" className="card" onClick={() => { setVista('arranque'); setError(''); }}>
                  <h2>Cuenta de arranque</h2>
                  <p>Crea al personal. No recibe, no dictamina, no publica y no paga. Solo se crea una vez.</p>
                </button>
              ) : null}
            </div>
          </>
        ) : (
          <Formulario
            vista={vista}
            alta={alta}
            error={error}
            onError={setError}
            onAlta={() => setAlta((valor) => !valor)}
            onVolver={() => { setVista('puerta'); setError(''); }}
            onEntrar={entrar}
            onArranque={() => setHaySuper(true)}
          />
        )}
    </Cascaron>
  );
}

function Formulario({
  vista,
  alta,
  error,
  onError,
  onAlta,
  onVolver,
  onEntrar,
  onArranque,
}: {
  vista: 'solicitante' | 'personal' | 'arranque';
  alta: boolean;
  error: string;
  onError: (valor: string) => void;
  onAlta: () => void;
  onVolver: () => void;
  onEntrar: (cuenta: CuentaTramite) => void;
  onArranque: () => void;
}) {
  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    onError('');
    const datos = Object.fromEntries(new FormData(evento.currentTarget).entries());
    try {
      if (vista === 'arranque') {
        const cuenta = await apiTramite<CuentaTramite>('/cuentas/super-admin', { method: 'POST', body: JSON.stringify(datos) });
        onArranque();
        onEntrar(cuenta);
        return;
      }
      const ruta = vista === 'solicitante' && alta ? '/cuentas/solicitante' : '/sesion';
      const cuerpo = vista === 'solicitante' && alta ? datos : { correo: datos.correo, password: datos.password, clase: vista === 'solicitante' ? 'solicitante' : 'personal' };
      const cuenta = await apiTramite<CuentaTramite>(ruta, { method: 'POST', body: JSON.stringify(cuerpo) });
      onEntrar(cuenta);
    } catch (causa) {
      onError(mensajeDe(causa));
    }
  }

  const creando = vista === 'arranque' || (vista === 'solicitante' && alta);
  return (
    <form onSubmit={enviar}>
      <button type="button" className="btn btn-outline" onClick={onVolver}>Volver</button>
      <h1>{vista === 'arranque' ? 'Cuenta de arranque' : vista === 'solicitante' ? 'Tu expediente' : 'Cuenta de personal'}</h1>
      <p className="subtitle">
        {vista === 'arranque'
          ? 'Esta cuenta administra las cuentas del personal. No dictamina ni paga. Solo se crea una vez.'
          : vista === 'solicitante'
            ? 'Creas tu cuenta. Después verás las convocatorias publicadas y solo lo que tú solicites.'
            : 'Entra con la cuenta que te asignaron. El puesto no se elige aquí.'}
      </p>
      <section className="bloque"><div className="grupo">
      {creando ? <label className="campo">Nombre<input name="nombre" required /></label> : null}
      <label className="campo">Correo<input name="correo" type="email" required /></label>
      <label className="campo">Contraseña<input name="password" type="password" required minLength={8} /></label>
      </div>
      {error ? <p className="aviso">{error}</p> : null}
      <button className={accion} type="submit" style={{ marginTop: 14 }}>{creando ? 'Crear cuenta' : 'Entrar'}</button>
      {vista === 'solicitante' ? (
        <button type="button" className="block text-sm text-[#355044]" onClick={onAlta}>
          {alta ? 'Ya tengo cuenta' : 'Crear una cuenta'}
        </button>
      ) : null}
      </section>
    </form>
  );
}

function Sesion({ cuenta }: { cuenta: CuentaTramite }) {
  if (cuenta.puesto === 'super_admin') return <PanelSuper />;
  if (cuenta.puesto === 'convocatorias') return <InicioConvocatorias />;
  if (cuenta.clase === 'solicitante') return <InicioSolicitante />;
  if (cuenta.puesto === 'delegacion') return <InicioDelegacion />;
  if (cuenta.puesto === 'unidad_juridica') return <InicioJuridico />;
  if (cuenta.puesto === 'area_tecnica') return <InicioTecnico />;
  if (cuenta.puesto === 'comite') return <><h1>Comité de Admisión y Seguimiento</h1><p className="subtitle">En esta pantalla se consultan los expedientes y se registran las resoluciones del comité.</p><div className="rejilla"><Link className="card" to="/tramite/comite"><h2>Bandeja</h2><p>Solicitudes con folio y su resolución.</p></Link><Link className="card" to="/tramite/comite/sesion"><h2>Sesión</h2><p>El cálculo de cada programa y sus criterios de priorización.</p></Link><Link className="card" to="/tramite/comite/resultados"><h2>Publicación</h2><p>Las tres listas de cada programa, después del acta.</p></Link><Link className="card" to="/tramite/comite/reintegros"><h2>Reintegros</h2><p>Hallazgos de la delegación y el acuerdo que pide el dinero de vuelta.</p></Link></div></>;
  if (cuenta.puesto === 'administracion_finanzas') return <><h1>Administración y Finanzas</h1><p className="subtitle">En esta pantalla se consulta la bolsa de cada programa, los datos bancarios del expediente y las solicitudes de recurso que ya turnó el área técnica.</p><div className="rejilla"><Link className="card" to="/tramite/finanzas"><h2>Contratos</h2><p>El contrato de adhesión que guarda Finanzas. El del área técnica sigue en su bandeja.</p></Link><Link className="card" to="/tramite/finanzas/presupuesto"><h2>Presupuesto</h2><p>La bolsa de cada programa y los movimientos del ejercicio.</p></Link><Link className="card" to="/tramite/finanzas/pagos"><h2>Datos de pago</h2><p>Banco, número de cuenta y CLABE guardados con el contrato de adhesión.</p></Link><Link className="card" to="/tramite/finanzas/pedidos"><h2>Pedidos de pago</h2><p>Aviso de la transferencia o del cheque que ya se emitió. El monto queda fijo.</p></Link><Link className="card" to="/tramite/finanzas/reintegros"><h2>Reintegros</h2><p>Cuenta de PROBOSQUE y el depósito que ya se hizo fuera del sistema.</p></Link></div></>;
  if (cuenta.puesto === 'fiduciaria') return <><h1>FIPASAHEM</h1><p className="subtitle">En esta pantalla se guarda el aviso del cheque nominativo que ya se emitió.</p><div className="rejilla"><Link className="card" to="/tramite/fiduciaria"><h2>Pedidos de cheque</h2><p>Fecha y póliza. Sin enlace al fideicomiso ni a un banco.</p></Link><Link className="card" to="/tramite/fiduciaria/reintegros"><h2>Reintegros</h2><p>Cuenta del fideicomiso y el depósito de Pago por Servicios Ambientales.</p></Link></div></>;
  if (cuenta.puesto === 'seguimiento') return <><h1>Seguimiento</h1><p className="subtitle">En esta pantalla están los expedientes cuyo contrato de adhesión ya está guardado. Cada paquete se consulta y se marca completo o pendiente.</p><div className="rejilla"><Link className="card" to="/tramite/seguimiento"><h2>Expedientes</h2><p>Visitas, cierre del programa y marca del paquete.</p></Link><Link className="card" to="/tramite/seguimiento/archivo"><h2>Archivo</h2><p>Apoyos cuyo seguimiento ya terminó y el pase a gestión documental.</p></Link></div></>;
  if (cuenta.puesto === 'gestion_documental') return <><h1>Gestión documental</h1><p className="subtitle">En esta pantalla se consultan los expedientes que seguimiento ya pasó. Cada uno trae tres archivos.</p><div className="rejilla"><Link className="card" to="/tramite/archivo"><h2>Expedientes</h2><p>Pagos, predio y administrativo. UIPPE ve las mismas descargas.</p></Link></div></>;
  if (cuenta.puesto === 'uippe') return <><h1>UIPPE</h1><p className="subtitle">En esta pantalla se consultan los expedientes recibidos y los conteos del ejercicio.</p><div className="rejilla"><Link className="card" to="/tramite/archivo"><h2>Expedientes</h2><p>Los tres archivos de cada apoyo que seguimiento ya pasó.</p></Link><Link className="card" to="/tramite/indicadores"><h2>Indicadores</h2><p>Beneficiario, lista de espera y fuera del programa.</p></Link></div></>;
  if (cuenta.puesto === 'organo_control') return <><h1>Órgano Interno de Control</h1><p className="subtitle">En esta pantalla se leen las quejas del apoyo y se guarda la respuesta.</p><div className="rejilla"><Link className="card" to="/tramite/quejas"><h2>Quejas</h2><p>Nombre, programa, predio y texto. La respuesta queda en el aviso de quien la presentó.</p></Link></div></>;
  if (cuenta.puesto === 'coordinacion_delegaciones') {
    return (
      <div className="space-y-6">
        <h1>Solicitudes</h1>
        <TablaSolicitudes encabezado="" texto="" />
      </div>
    );
  }
  return (
    <div className="space-y-8">
      <div className="space-y-4">
        <h1>Inicio</h1>
        <p className="subtitle">Tu puesto todavía no tiene una bandeja. Puedes consultar las convocatorias publicadas.</p>
      </div>
      <ListaPublica />
    </div>
  );
}

function PanelSuper() {
  const [ver, setVer] = useState<'cuentas' | 'solicitudes' | 'convocatorias'>('cuentas');
  return (
    <>
      <div className="fila">
        <div><h1>Cuentas</h1><p className="subtitle">Creas y cambias las cuentas del personal. Desde aquí no se tramita una solicitud.</p></div>
        <div className="acciones">
          <button type="button" className={ver === 'solicitudes' ? accion : secundario} onClick={() => setVer('solicitudes')}>Solicitudes</button>
          <button type="button" className={ver === 'convocatorias' ? accion : secundario} onClick={() => setVer('convocatorias')}>Convocatorias</button>
          <Link className={accion} to="/tramite/cuentas/nueva">Nueva cuenta</Link>
        </div>
      </div>
      {ver === 'cuentas' ? <AdminCuentas /> : null}
      {ver === 'solicitudes' ? <TablaSolicitudes encabezado="Solicitudes" texto="Incluye borradores. Desde aquí no se aprueba, no se publica y no se recibe." /> : null}
      {ver === 'convocatorias' ? <TablaConvocatoriasAuditoria /> : null}
    </>
  );
}

function InicioJuridico() {
  return (
    <>
      <h1>Dictamen jurídico</h1>
      <p className="subtitle">En esta pantalla se entra a las solicitudes ya recibidas para registrar el dictamen jurídico.</p>
      <section className="rejilla">
        <Link className="card" to="/tramite/bandeja"><strong>Bandeja</strong><span>Solicitudes recibidas, con folio, listas para el dictamen.</span></Link>
        <Link className="card" to="/tramite/juridica/reintegros"><strong>Reintegros</strong><span>Avisos de reintegro que todavía no tienen depósito.</span></Link>
      </section>
    </>
  );
}

function InicioTecnico() {
  return (
    <>
      <h1>Dictamen técnico</h1>
      <p className="subtitle">En esta pantalla se entra a las solicitudes con dictamen jurídico para registrar el dictamen técnico.</p>
      <section className="rejilla">
        <Link className="card" to="/tramite/bandeja"><strong>Bandeja</strong><span>Consulta las solicitudes recibidas y en dictaminación.</span></Link>
        <Link className="card" to="/tramite/listas"><strong>Listas</strong><span>Factibles y no factibles de los cinco programas, con los criterios de priorización.</span></Link>
        <Link className="card" to="/tramite/adhesion"><strong>Adhesión</strong><span>Contratos de adhesión de las personas beneficiarias.</span></Link>
        <Link className="card" to="/tramite/pedidos"><strong>Pedidos de pago</strong><span>Oficios que ya mandaron las delegaciones, para turnarlos.</span></Link>
      </section>
    </>
  );
}

function InicioDelegacion() {
  return (
    <>
      <h1>Recepción</h1>
      <p className="subtitle">Entras a la bandeja o abres una solicitud.</p>
      <section className="rejilla">
        <Link className="card" to="/tramite/bandeja"><strong>Bandeja</strong><span>Solicitudes enviadas a esta delegación, con el nombre de quien las envió.</span></Link>
        <Link className="card" to="/tramite/recepcion"><strong>Recepción</strong><span>Lo que se llenó, el mapa del predio y el shapefile.</span></Link>
        <Link className="card" to="/tramite/pedidos"><strong>Pedidos de pago</strong><span>Oficio de solicitud de pago de cada ministración.</span></Link>
        <Link className="card" to="/tramite/periodo"><strong>Seguimiento</strong><span>Visitas del apoyo y el cierre de cada programa.</span></Link>
      </section>
    </>
  );
}

export function BandejaDelegacion() {
  const cuenta = leerCuenta();
  const juridica = cuenta?.puesto === 'unidad_juridica';
  const tecnica = cuenta?.puesto === 'area_tecnica';
  return (
    <Cascaron>
      <h1>Bandeja</h1>
      <p className="subtitle">{tecnica ? 'En esta pantalla se consultan las solicitudes con dictamen jurídico para registrar el dictamen técnico.' : juridica ? 'En esta pantalla se consultan las solicitudes ya recibidas.' : `Solicitudes enviadas a ${cuenta?.delegacion || 'tu delegación'}. Abre una para ver el predio, el mapa y el shapefile.`}</p>
      <TablaSolicitudes encabezado="" texto="" />
    </Cascaron>
  );
}

export function EntradaRecepcion() {
  const [destino, setDestino] = useState<number | null>(null);
  const [vacio, setVacio] = useState(false);

  useEffect(() => {
    apiTramite<Solicitud[]>('/solicitudes')
      .then((filas) => {
        if (filas[0]) setDestino(filas[0].id);
        else setVacio(true);
      })
      .catch(() => setVacio(true));
  }, []);

  if (destino) return <Navigate to={`/tramite/solicitudes/${destino}`} replace />;
  return (
    <Cascaron>
      <h1>Recepción</h1>
      <p className="subtitle">Abres la solicitud enviada para ver lo que se llenó y recibirla.</p>
      <p className="nota">{vacio ? 'Todavía no hay una solicitud enviada a esta delegación.' : 'Cargando…'}</p>
    </Cascaron>
  );
}

function AdminCuentas() {
  const [filas, setFilas] = useState<Personal[]>([]);
  const [delegaciones, setDelegaciones] = useState<string[]>([]);
  const [pagina, setPagina] = useState(0);
  const [error, setError] = useState('');

  async function cargar() {
    const lista = await apiTramite<Personal[]>('/cuentas');
    setFilas(lista);
    return lista;
  }

  useEffect(() => {
    cargar().catch((causa) => setError(mensajeDe(causa)));
    apiTramite<string[]>('/delegaciones').then(setDelegaciones).catch(() => setDelegaciones([]));
  }, []);

  async function cambiar(fila: Personal, cuerpo: Record<string, unknown>) {
    setError('');
    try {
      await apiTramite(`/cuentas/${fila.id}`, { method: 'PATCH', body: JSON.stringify(cuerpo) });
      await cargar();
    } catch (causa) {
      setError(mensajeDe(causa));
    }
  }

  const paginas = Math.max(1, Math.ceil(filas.length / POR_PAGINA));
  const paginaSegura = Math.min(pagina, paginas - 1);
  const inicio = paginaSegura * POR_PAGINA;
  const visibles = filas.slice(inicio, inicio + POR_PAGINA);

  return (
    <>
      {error ? <p className="aviso">{error}</p> : null}
      {filas.length === 0 ? (
        <p className="nota">Todavía no hay cuentas de personal.</p>
      ) : (
        <section className="tabla">
            <table>
              <thead>
                <tr>
                  <th>Persona</th>
                  <th>Correo</th>
                  <th>Puesto</th>
                  <th>Delegación</th>
                  <th>Estado</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {visibles.map((fila) => (
                  <tr key={`${fila.id}-${fila.puesto}-${fila.delegacion}-${fila.activo}`} className="border-b border-[#6B8B78]/20 align-middle">
                    <td className="px-3 py-4 font-medium">{fila.nombre}</td>
                    <td className="px-3 py-4 text-[#355044]">{fila.correo}</td>
                    <td className="px-3 py-4">
                      <select name="puesto" form={`cuenta-${fila.id}`} defaultValue={fila.puesto || 'convocatorias'} className={celda} aria-label={`Puesto de ${fila.nombre}`}>
                        {PUESTOS.map((puesto) => <option key={puesto.id} value={puesto.id}>{puesto.nombre}</option>)}
                      </select>
                    </td>
                    <td className="px-3 py-4">
                      <select name="delegacion" form={`cuenta-${fila.id}`} defaultValue={fila.delegacion || ''} className={celda} aria-label={`Delegación de ${fila.nombre}`}>
                        <option value="">Sin delegación</option>
                        {delegaciones.map((nombre) => <option key={nombre} value={nombre}>{nombre}</option>)}
                      </select>
                    </td>
                    <td className="px-3 py-4">{fila.activo ? 'Activa' : 'Desactivada'}</td>
                    <td className="px-3 py-4">
                      <div className="flex flex-wrap gap-2">
                        <button className={secundario} type="submit" form={`cuenta-${fila.id}`}>Guardar</button>
                        <button type="button" className={secundario} onClick={() => cambiar(fila, { activo: !fila.activo })}>
                          {fila.activo ? 'Desactivar' : 'Activar'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {visibles.map((fila) => (
              <form
                key={fila.id}
                id={`cuenta-${fila.id}`}
                className="hidden"
                onSubmit={(evento) => {
                  evento.preventDefault();
                  const datos = Object.fromEntries(new FormData(evento.currentTarget).entries());
                  cambiar(fila, { puesto: datos.puesto, delegacion: datos.delegacion || null });
                }}
              />
            ))}
        </section>
      )}
      <div className="acciones" style={{ marginTop: 16 }}>
        <button type="button" className={secundario} disabled={paginaSegura === 0} onClick={() => setPagina(paginaSegura - 1)}>Anterior</button>
        <button type="button" className={secundario} disabled={paginaSegura >= paginas - 1} onClick={() => setPagina(paginaSegura + 1)}>Siguiente</button>
      </div>
    </>
  );
}

function InicioSolicitante() {
  const [filas, setFilas] = useState<{ id: number; programa: string; nombre_predio?: string; municipio: string; delegacion: string; estado: string; dictamen_juridico?: string; resolucion?: { resultado: string } | null; contrato?: { formalizado: boolean } | null; entregas?: { id: number }[] }[]>([]);
  const [avisos, setAvisos] = useState(0);

  useEffect(() => {
    apiTramite<typeof filas>('/solicitudes').then((lista) => {
      setFilas(lista);
      setAvisos(lista.filter((fila) => fila.estado === 'recibida' || fila.estado === 'subsanacion' || fila.dictamen_juridico === 'procedente' || fila.dictamen_juridico === 'no_procedente' || fila.resolucion || fila.contrato?.formalizado || (fila.entregas || []).length > 0).length);
    }).catch(() => setFilas([]));
  }, []);

  const primera = filas[0];
  return (
    <>
      <div className="fila">
        <div>
          <h1>Tu trámite</h1>
          <p className="subtitle">Ves tu predio y pasas a las convocatorias o a tu expediente.</p>
        </div>
        <Link className="btn btn-primary" to="/tramite/expediente">Ver expediente</Link>
      </div>
      <div className="rejilla">
        <article className="card">
          {primera ? <span className="estado">{etiquetaEstado(primera.estado)}</span> : null}
          <h2>{primera?.nombre_predio || (primera?.estado === 'borrador' ? 'Borrador' : 'Sin predio')}</h2>
          <p>{primera ? `${PROGRAMAS[primera.programa] || primera.programa}. ${primera.municipio || 'Sin municipio'}.` : 'Todavía no abres una solicitud.'}</p>
          {primera ? <Link className="btn btn-outline" to={`/tramite/solicitudes/${primera.id}`} style={{ marginTop: 12 }}>{primera.estado === 'borrador' ? 'Continuar' : 'Abrir'}</Link> : null}
        </article>
        <article className="card">
          <span className="num">{avisos}</span>
          <h2>{avisos === 1 ? 'Aviso nuevo' : 'Avisos'}</h2>
          <p>Se leen en Avisos. El correo se guarda y no se envía.</p>
        </article>
        <article className="card">
          <h2>Otra solicitud</h2>
          <p>Puedes abrir otra del mismo programa mientras la recepción siga abierta.</p>
          <Link className="btn btn-outline" to="/tramite/convocatorias" style={{ marginTop: 12 }}>Ver convocatorias</Link>
        </article>
      </div>
    </>
  );
}

function InicioConvocatorias() {
  const [abiertas, setAbiertas] = useState(0);

  useEffect(() => {
    apiTramite<{ lectura: string }[]>('/convocatorias').then((lista) => {
      setAbiertas(lista.filter((fila) => fila.lectura === 'Recepción abierta').length);
    }).catch(() => setAbiertas(0));
  }, []);

  return (
    <>
      <div className="fila">
        <div><h1>Convocatorias</h1><p className="subtitle">En esta pantalla se ve cuántas convocatorias están recibiendo solicitudes.</p></div>
        <Link className="btn btn-primary" to="/tramite/convocatorias/nueva">Crear convocatoria</Link>
      </div>
      <div className="rejilla">
        <article className="card"><span className="num">{abiertas}</span><h2>En recepción</h2><p>La fecha de operación manda, no el día del servidor.</p></article>
        <article className="card"><h2>Si queda recurso</h2><p>Puedes abrir una segunda convocatoria. La primera sigue consultable.</p></article>
      </div>
    </>
  );
}

function etiquetaEstado(estado: string) {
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
