import { Fragment, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { abrirArchivo, apiTramite, leerCuenta } from './cliente';
import { Cascaron, accion, campo, secundario } from './Cascaron';
const POR_PAGINA = 5;

const PROGRAMAS = [
  { clave: 'CC', nombre: 'Capturando Carbono' },
  { clave: 'PSA', nombre: 'Pago por Servicios Ambientales Hidrológicos' },
  { clave: 'RHF', nombre: 'Restauración Hidrológico-Forestal' },
  { clave: 'PS', nombre: 'Plantaciones Sustentables' },
  { clave: 'MFS', nombre: 'Manejo Forestal Sustentable' },
];

type Programa = { clave: string; nombre: string };
type Anexo = { id: number; nombre: string; tipo: string; programa: string | null; nombre_programa: string | null };
type RenglonPublicado = { folio: string; municipio: string; delegacion: string; modalidad: string; superficie: string | null; monto: string | null; motivo: string; lugar: number | null };
type PublicacionLista = { tipo?: string; sesion?: string; acuerdo?: string; fecha?: string; pdf_id: number | null; beneficiarios: RenglonPublicado[]; espera: RenglonPublicado[]; no_factibles: RenglonPublicado[] };
type ListaPublicada = { programa: string; nombre_programa: string; pdf_id?: number | null; beneficiarios?: RenglonPublicado[]; espera?: RenglonPublicado[]; no_factibles?: RenglonPublicado[]; vigente?: PublicacionLista; anteriores?: PublicacionLista[] };
const NOMBRES_PUBLICACION: Record<string, string> = { primera: 'Primera publicación', asignacion_posterior: 'Asignación posterior', reasignacion: 'Reasignación', correccion: 'Corrección' };
type Convocatoria = {
  id: number;
  titulo: string;
  texto: string;
  vigencia_inicio: string;
  vigencia_fin: string;
  estado: string;
  tipo?: string;
  lectura: string;
  tiene_pdf: boolean;
  tiene_reglas?: boolean;
  programas: Programa[];
  documentos: string[];
  anexos: Anexo[];
  resultado?: { id: number; nombre: string } | null;
  listas?: ListaPublicada[];
};

function monedaPublica(valor: string | null) {
  if (valor == null || valor === '') return '—';
  const numero = Number(valor);
  if (Number.isNaN(numero)) return '—';
  return numero.toLocaleString('es-MX', { style: 'currency', currency: 'MXN', maximumFractionDigits: 0 });
}

function hectareasPublicas(valor: string | null) {
  if (valor == null || valor === '') return '—';
  const numero = Number(valor);
  if (Number.isNaN(numero)) return '—';
  return `${numero.toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha`;
}

function TablasPublicadas({ convocatoriaId, titulo, datos, onError }: { convocatoriaId: number; titulo: string; datos: PublicacionLista; onError: (texto: string) => void }) {
  const grupos = new Map<string, RenglonPublicado[]>();
  datos.beneficiarios.forEach((item) => {
    const delegacion = item.delegacion || 'Sin delegación';
    grupos.set(delegacion, [...(grupos.get(delegacion) || []), item]);
  });
  const totalHa = datos.beneficiarios.reduce((total, item) => total + (Number(item.superficie) || 0), 0);
  const totalMonto = datos.beneficiarios.reduce((total, item) => total + (Number(item.monto) || 0), 0);
  const tipo = NOMBRES_PUBLICACION[datos.tipo || ''] || '';
  return (
    <section className="consulta-bloque">
      <h2>{titulo}</h2>
      <p className="nota">{[tipo, datos.fecha, datos.sesion ? `Sesión ${datos.sesion}` : '', datos.acuerdo ? `Acuerdo ${datos.acuerdo}` : ''].filter(Boolean).join(' · ') || 'Lista publicada.'}</p>
      <h3>Personas beneficiarias</h3>
      <div className="tabla" style={{ overflowX: 'auto' }}>
        <table>
          <thead><tr><th>Delegación</th><th>Folio</th><th>Municipio</th><th>Modalidad</th><th>Superficie asignada</th><th>Monto</th></tr></thead>
          <tbody>
            {[...grupos.entries()].map(([delegacion, items]) => {
              const ha = items.reduce((total, item) => total + (Number(item.superficie) || 0), 0);
              const monto = items.reduce((total, item) => total + (Number(item.monto) || 0), 0);
              return (
                <Fragment key={delegacion}>
                  {items.map((item, indice) => (
                    <tr key={`${titulo}-${delegacion}-${indice}`}>
                      <td>{delegacion}</td><td>{item.folio}</td><td>{item.municipio || '—'}</td><td>{item.modalidad || 'N/A'}</td><td>{hectareasPublicas(item.superficie)}</td><td>{monedaPublica(item.monto)}</td>
                    </tr>
                  ))}
                  <tr className="sub"><td>{delegacion}</td><td colSpan={3}>Subtotal</td><td>{hectareasPublicas(String(ha))}</td><td>{monedaPublica(String(monto))}</td></tr>
                </Fragment>
              );
            })}
            {datos.beneficiarios.length ? <tr className="sub"><td>Estado</td><td colSpan={3}>Total</td><td>{hectareasPublicas(String(totalHa))}</td><td>{monedaPublica(String(totalMonto))}</td></tr> : null}
          </tbody>
        </table>
        {datos.beneficiarios.length === 0 ? <p className="nota">No hay personas beneficiarias en esta lista.</p> : null}
      </div>
      <h3>Lista de espera</h3>
      <div className="tabla" style={{ overflowX: 'auto' }}>
        <table>
          <thead><tr><th>Lugar</th><th>Folio</th><th>Municipio</th><th>Monto</th><th>Por qué quedó aquí</th></tr></thead>
          <tbody>
            {datos.espera.map((item) => (
              <tr key={`${titulo}-espera-${item.folio}`}><td>{item.lugar || '—'}</td><td>{item.folio}</td><td>{item.municipio || '—'}</td><td>{monedaPublica(item.monto)}</td><td>{item.motivo || '—'}</td></tr>
            ))}
          </tbody>
        </table>
        {datos.espera.length === 0 ? <p className="nota">No hay solicitudes en espera.</p> : null}
      </div>
      <h3>No factibles</h3>
      <div className="tabla" style={{ overflowX: 'auto' }}>
        <table>
          <thead><tr><th>Folio</th><th>Municipio</th><th>Motivo</th></tr></thead>
          <tbody>
            {datos.no_factibles.map((item) => (
              <tr key={`${titulo}-no-${item.folio}`}><td>{item.folio}</td><td>{item.municipio || '—'}</td><td>{item.motivo || '—'}</td></tr>
            ))}
          </tbody>
        </table>
        {datos.no_factibles.length === 0 ? <p className="nota">No hay solicitudes no factibles.</p> : null}
      </div>
      {datos.pdf_id ? <button type="button" className={accion} onClick={() => abrirArchivo(`/api/tramite/v1/convocatorias/${convocatoriaId}/anexos/${datos.pdf_id}/archivo`).catch((causa) => onError(mensajeDe(causa)))}>Descargar PDF</button> : null}
    </section>
  );
}

function ListasAnidadas({ fila, onError }: { fila: Convocatoria; onError: (texto: string) => void }) {
  const listas = fila.listas || [];
  if (listas.length === 0 && !fila.resultado) {
    return <section className="consulta-bloque"><h2>Listas publicadas</h2><p className="nota">El comité todavía no publica las listas de esta convocatoria.</p></section>;
  }
  return (
    <>
      {listas.map((lista) => {
        const vigente = lista.vigente || { pdf_id: lista.pdf_id ?? null, beneficiarios: lista.beneficiarios || [], espera: lista.espera || [], no_factibles: lista.no_factibles || [] };
        return (
          <Fragment key={lista.programa}>
            <TablasPublicadas convocatoriaId={fila.id} titulo={`Listas de ${lista.nombre_programa}`} datos={vigente} onError={onError} />
            {(lista.anteriores || []).map((anterior, indice) => (
              <TablasPublicadas key={`${lista.programa}-anterior-${indice}`} convocatoriaId={fila.id} titulo={`Publicación anterior de ${lista.nombre_programa}`} datos={anterior} onError={onError} />
            ))}
          </Fragment>
        );
      })}
      {fila.resultado ? (
        <section className="consulta-bloque">
          <h2>Resultados del comité</h2>
          <p className="nota">Quien quedó con asignación de recursos firma el contrato en persona, en los diez días hábiles siguientes a la publicación de esta lista.</p>
          <button type="button" className={accion} onClick={() => abrirArchivo(`/api/tramite/v1/convocatorias/${fila.id}/anexos/${fila.resultado?.id}/archivo`).catch((causa) => onError(mensajeDe(causa)))}>Descargar PDF</button>
        </section>
      ) : null}
    </>
  );
}
type AnexoNuevo = { nombre: string; tipo: 'material' | 'resultado'; programa: string; archivo: File | null };

function faltantesDe(fila: Convocatoria) {
  const faltan: string[] = [];
  if (!fila.titulo.trim()) faltan.push('el título');
  if (!fila.texto.trim()) faltan.push('el texto');
  if (!fila.vigencia_inicio || !fila.vigencia_fin || fila.vigencia_fin < fila.vigencia_inicio) faltan.push('fechas de recepción válidas');
  if (fila.programas.length !== 1) faltan.push('un programa');
  if (!fila.tiene_pdf) faltan.push('el PDF');
  return faltan;
}

function mensajeDe(error: unknown) {
  return error instanceof Error ? error.message : 'No se pudo completar la operación';
}

function textoConvocatoria(valor: string | undefined) {
  const limpio = (valor || '').trim();
  if (limpio === 'El trámite es gratuito.') return '';
  return valor || '';
}

function nombresPrograma(fila: Convocatoria) {
  return fila.programas.map((programa) => programa.nombre).join(', ') || 'Sin programas';
}

function enlacesSolicitar(fila: Convocatoria) {
  if (fila.programas.length <= 1) {
    const clave = fila.programas[0]?.clave || '';
    return [{ clave: clave || 'unico', nombre: 'Solicitar', to: `/tramite/solicitudes/nueva?convocatoria=${fila.id}${clave ? `&programa=${clave}` : ''}` }];
  }
  return fila.programas.map((programa) => ({
    clave: programa.clave,
    nombre: `Solicitar ${programa.nombre}`,
    to: `/tramite/solicitudes/nueva?convocatoria=${fila.id}&programa=${programa.clave}`,
  }));
}

function Paginador({ pagina, total, onPagina }: { pagina: number; total: number; onPagina: (valor: number) => void }) {
  const paginas = Math.max(1, Math.ceil(total / POR_PAGINA));
  const segura = Math.min(pagina, paginas - 1);
  if (total === 0) return null;
  return (
    <div className="paginador">
      <button type="button" className={secundario} disabled={segura === 0} onClick={() => onPagina(segura - 1)}>Anterior</button>
      {Array.from({ length: paginas }, (_, indice) => (
        <button key={indice} type="button" className={indice === segura ? accion : secundario} onClick={() => onPagina(indice)}>{indice + 1}</button>
      ))}
      <button type="button" className={secundario} disabled={segura >= paginas - 1} onClick={() => onPagina(segura + 1)}>Siguiente</button>
    </div>
  );
}

export function Marco({ children, programa }: { children: ReactNode; ancho?: string; programa?: string }) {
  return <Cascaron programa={programa}>{children}</Cascaron>;
}

export function PaginaConvocatorias() {
  const cuenta = leerCuenta();
  return (
    <Cascaron>
      {cuenta?.puesto === 'convocatorias' || cuenta?.puesto === 'super_admin'
        ? <AdminConvocatorias />
        : <ListaPublica aplicar={cuenta?.clase === 'solicitante'} />}
    </Cascaron>
  );
}

export function ListaPublica({ aplicar = false }: { aplicar?: boolean }) {
  const cuenta = leerCuenta();
  const publica = !cuenta;
  const [filas, setFilas] = useState<Convocatoria[]>([]);
  const [pagina, setPagina] = useState(0);
  const [error, setError] = useState('');

  useEffect(() => {
    apiTramite<Convocatoria[]>('/convocatorias')
      .then((lista) => setFilas(lista.filter((fila) => fila.estado === 'publicada' || fila.estado === 'historica')))
      .catch((causa) => setError(mensajeDe(causa)));
  }, []);

  const vigentes = filas.filter((fila) => fila.estado === 'publicada');
  const pasadas = filas.filter((fila) => fila.estado === 'historica');
  const inicio = Math.min(pagina, Math.max(0, Math.ceil(vigentes.length / POR_PAGINA) - 1)) * POR_PAGINA;
  const visibles = vigentes.slice(inicio, inicio + POR_PAGINA);

  return (
    <>
      <div className="fila">
        <div>
          <h1>{publica ? 'Convocatorias 2026' : 'Convocatorias'}</h1>
          <p className="subtitle">{publica ? 'Consultas las convocatorias vigentes y las de ejercicios cerrados. Para solicitar, entra con tu cuenta.' : 'Ves las convocatorias abiertas y eliges una para solicitar. Un ejercicio cerrado se consulta aparte y no recibe solicitudes nuevas.'}</p>
        </div>
        {publica ? <Link className={accion} to="/tramite">Entrar para solicitar</Link> : null}
      </div>
      {error ? <p className="aviso">{error}</p> : null}
      {vigentes.length === 0 ? <p className="nota">Todavía no hay convocatorias vigentes.</p> : null}
      {vigentes.length > 0 ? (
        <section className="tabla"><table>
          <thead><tr><th>Título</th><th>Recepción</th><th></th></tr></thead>
          <tbody>
            {visibles.map((fila) => (
              <tr key={fila.id}>
                <td>{fila.titulo}</td>
                <td>{fila.lectura === 'Recepción abierta' ? `Hasta el ${fila.vigencia_fin}` : fila.lectura}</td>
                <td className="acciones">
                  <Link className={secundario} to={`/tramite/convocatorias/${fila.id}`}>Ver</Link>
                  {aplicar && fila.lectura === 'Recepción abierta' ? enlacesSolicitar(fila).map((enlace) => (
                    <Link key={enlace.clave} className={accion} to={enlace.to}>{enlace.nombre}</Link>
                  )) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table></section>
      ) : null}
      <Paginador pagina={pagina} total={vigentes.length} onPagina={setPagina} />
      {pasadas.length === 0 ? null : <>
        <h2 style={{ marginTop: 28 }}>Convocatorias pasadas</h2>
        <p className="nota">El ejercicio ya cerró. Se consulta el documento y no se reciben solicitudes nuevas.</p>
        <section className="tabla"><table>
          <thead><tr><th>Título</th><th>Estado</th><th></th></tr></thead>
          <tbody>
            {pasadas.map((fila) => (
              <tr key={fila.id}>
                <td>{fila.titulo}</td>
                <td>{fila.lectura}</td>
                <td className="acciones"><Link className={secundario} to={`/tramite/convocatorias/${fila.id}`}>Ver</Link></td>
              </tr>
            ))}
          </tbody>
        </table></section>
      </>}
    </>
  );
}

export function AdminConvocatorias() {
  const navigate = useNavigate();
  const [filas, setFilas] = useState<Convocatoria[]>([]);
  const [pagina, setPagina] = useState(0);
  const [error, setError] = useState('');

  useEffect(() => {
    apiTramite<Convocatoria[]>('/convocatorias').then(setFilas).catch((causa) => setError(mensajeDe(causa)));
  }, []);

  function publicar(fila: Convocatoria) {
    const faltan = faltantesDe(fila);
    if (faltan.length > 0) {
      navigate(`/tramite/convocatorias/${fila.id}/editar`, { state: { faltan } });
      return;
    }
    setError('');
    apiTramite(`/convocatorias/${fila.id}/publicar`, { method: 'POST' })
      .then(() => apiTramite<Convocatoria[]>('/convocatorias'))
      .then(setFilas)
      .catch((causa) => setError(mensajeDe(causa)));
  }

  const vigentes = filas.filter((fila) => fila.estado !== 'historica');
  const pasadas = filas.filter((fila) => fila.estado === 'historica');
  const inicio = Math.min(pagina, Math.max(0, Math.ceil(vigentes.length / POR_PAGINA) - 1)) * POR_PAGINA;
  const visibles = vigentes.slice(inicio, inicio + POR_PAGINA);

  return (
    <>
      <div className="fila">
        <div><h1>Convocatorias</h1><p className="subtitle">Aquí están las convocatorias abiertas, en borrador o ya publicadas. Las de un ejercicio cerrado quedan en la tabla de pasadas y no impiden crear otra del mismo programa.</p></div>
        <Link className={accion} to="/tramite/convocatorias/nueva">Crear</Link>
      </div>
      {error ? <p className="aviso">{error}</p> : null}
      {vigentes.length === 0 ? <p className="nota">Todavía no hay convocatorias abiertas.</p> : null}
      {vigentes.length > 0 ? (
        <section className="tabla"><table>
          <thead><tr><th>Título</th><th>Programa</th><th>Fin</th><th>Estado</th><th></th></tr></thead>
          <tbody>
            {visibles.map((fila) => (
              <tr key={fila.id}>
                <td>{fila.titulo}</td>
                <td>{nombresPrograma(fila)}</td>
                <td>{fila.vigencia_fin}</td>
                <td><span className="estado">{fila.lectura}</span></td>
                <td className="acciones">
                  <Link className={secundario} to={`/tramite/convocatorias/${fila.id}`}>Ver</Link>
                  {fila.estado === 'borrador' ? <Link className={secundario} to={`/tramite/convocatorias/${fila.id}/editar`}>Editar</Link> : null}
                  {fila.estado === 'borrador' ? <button type="button" className={accion} onClick={() => publicar(fila)}>Publicar</button> : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table></section>
      ) : null}
      <Paginador pagina={pagina} total={vigentes.length} onPagina={setPagina} />
      {pasadas.length === 0 ? null : <>
        <h2 style={{ marginTop: 28 }}>Convocatorias pasadas</h2>
        <section className="tabla"><table>
          <thead><tr><th>Título</th><th>Programa</th><th>Estado</th><th></th></tr></thead>
          <tbody>
            {pasadas.map((fila) => (
              <tr key={fila.id}>
                <td>{fila.titulo}</td>
                <td>{nombresPrograma(fila)}</td>
                <td><span className="estado">{fila.lectura}</span></td>
                <td className="acciones"><Link className={secundario} to={`/tramite/convocatorias/${fila.id}`}>Ver</Link></td>
              </tr>
            ))}
          </tbody>
        </table></section>
      </>}
    </>
  );
}

export function DetalleConvocatoria() {
  const { id } = useParams();
  const cuenta = leerCuenta();
  const [fila, setFila] = useState<Convocatoria | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    apiTramite<Convocatoria>(`/convocatorias/${id}`).then(setFila).catch((causa) => setError(mensajeDe(causa)));
  }, [id]);

  const anexos = fila?.anexos.filter((anexo) => anexo.tipo === 'material') || [];

  return (
    <Marco programa={String(fila?.id) === id && fila?.programas.length === 1 ? fila.programas[0].clave : undefined}>
      <Link to="/tramite/convocatorias" className="btn btn-outline">Volver</Link>
      {error ? <p className="aviso">{error}</p> : null}
      {fila ? (
        <article className="consulta">
          <div className="consulta-cabecera">
            <div>
              <h1>{fila.titulo}</h1>
              <p className="subtitle">En esta pantalla se consulta la convocatoria.</p>
            </div>
            <span className="estado">{fila.lectura}</span>
          </div>
          <dl className="datos">
            <div><dt>Programa</dt><dd>{nombresPrograma(fila)}</dd></div>
            <div><dt>Inicio de recepción</dt><dd>{fila.vigencia_inicio}</dd></div>
            <div><dt>Fin de recepción</dt><dd>{fila.vigencia_fin}</dd></div>
          </dl>
          <section className="consulta-bloque">
            <h2>Texto</h2>
            <p className="texto">{textoConvocatoria(fila.texto) || 'Esta convocatoria no tiene texto.'}</p>
          </section>
          <section className="consulta-bloque">
            <h2>Documento de la convocatoria</h2>
            {fila.tiene_pdf ? (
              <button type="button" className={accion} onClick={() => abrirArchivo(`/api/tramite/v1/convocatorias/${fila.id}/pdf`).catch((causa) => setError(mensajeDe(causa)))}>Descargar PDF</button>
            ) : <p className="nota">Esta convocatoria no tiene PDF.</p>}
          </section>
          <section className="consulta-bloque">
            <h2>Documento de reglas de negocio</h2>
            {fila.tiene_reglas ? (
              <button type="button" className={accion} onClick={() => abrirArchivo(`/api/tramite/v1/convocatorias/${fila.id}/reglas`).catch((causa) => setError(mensajeDe(causa)))}>Descargar documento</button>
            ) : <p className="nota">Esta convocatoria no tiene documento de reglas de negocio.</p>}
          </section>
          <ListasAnidadas fila={fila} onError={setError} />
          <section className="consulta-bloque">
            <h2>Anexos</h2>
            {anexos.length === 0 ? <p className="nota">Esta convocatoria no tiene anexos.</p> : anexos.map((anexo) => (
              <div key={anexo.id} className="anexo-fila">
                <p>{anexo.nombre}</p>
                <button type="button" className={secundario} onClick={() => abrirArchivo(`/api/tramite/v1/convocatorias/${fila.id}/anexos/${anexo.id}/archivo`).catch((causa) => setError(mensajeDe(causa)))}>Descargar</button>
              </div>
            ))}
          </section>
          {cuenta?.clase === 'solicitante' && fila.lectura === 'Recepción abierta' ? (
            <div className="acciones">
              {enlacesSolicitar(fila).map((enlace) => (
                <Link key={enlace.clave} className={accion} to={enlace.to}>{enlace.nombre}</Link>
              ))}
            </div>
          ) : null}
        </article>
      ) : null}
    </Marco>
  );
}

export function FormularioConvocatoria() {
  const { id } = useParams();
  const navigate = useNavigate();
  const ubicacion = useLocation().state as { faltan?: string[]; error?: string } | null;
  const faltan = ubicacion?.faltan || [];
  const cuenta = leerCuenta();
  const [fila, setFila] = useState<Convocatoria | null>(null);
  const [programas, setProgramas] = useState<string[]>([]);
  const [anexosNuevos, setAnexosNuevos] = useState<AnexoNuevo[]>([]);
  const [pdfNombre, setPdfNombre] = useState('');
  const [reglasNombre, setReglasNombre] = useState('');
  const [error, setError] = useState(ubicacion?.error || '');
  const [ocupados, setOcupados] = useState<string[]>([]);
  const pdfRef = useRef<HTMLInputElement>(null);
  const reglasRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    apiTramite<Convocatoria[]>('/convocatorias').then((filas) => {
      const tomadas = filas
        .filter((item) => String(item.id) !== id)
        .flatMap((item) => item.programas.map((programa) => programa.clave));
      setOcupados(tomadas);
    }).catch((causa) => setError(mensajeDe(causa)));
    if (!id) return;
    apiTramite<Convocatoria>(`/convocatorias/${id}`).then((cuerpo) => {
      setFila(cuerpo);
      setProgramas(cuerpo.programas.map((programa) => programa.clave));
    }).catch((causa) => setError(mensajeDe(causa)));
  }, [id]);

  if (cuenta?.puesto !== 'convocatorias') {
    return <Marco><p>Esta cuenta no administra convocatorias.</p></Marco>;
  }

  function alternarPrograma(clave: string) {
    if (ocupados.includes(clave)) return;
    setProgramas([clave]);
  }

  function datosDe(formulario: HTMLFormElement) {
    const datos = new FormData(formulario);
    return {
      titulo: String(datos.get('titulo') || ''),
      texto: String(datos.get('texto') || ''),
      vigencia_inicio: String(datos.get('vigencia_inicio') || ''),
      vigencia_fin: String(datos.get('vigencia_fin') || ''),
      tipo: 'individual',
      programas,
      documentos: [],
    };
  }

  async function subirExtras(convocatoriaId: number, formulario: HTMLFormElement) {
    const pdf = formulario.querySelector<HTMLInputElement>('input[name="pdf"]')?.files?.[0];
    if (pdf) {
      const cuerpo = new FormData();
      cuerpo.append('pdf', pdf);
      await apiTramite(`/convocatorias/${convocatoriaId}/pdf`, { method: 'POST', body: cuerpo });
    }
    const reglas = formulario.querySelector<HTMLInputElement>('input[name="reglas"]')?.files?.[0];
    if (reglas) {
      const cuerpo = new FormData();
      cuerpo.append('reglas', reglas);
      await apiTramite(`/convocatorias/${convocatoriaId}/reglas`, { method: 'POST', body: cuerpo });
    }
    for (const anexo of anexosNuevos) {
      const programa = programas.includes(anexo.programa) ? anexo.programa : programas[0];
      if (!anexo.nombre.trim() || !anexo.archivo || !programa) continue;
      const cuerpo = new FormData();
      cuerpo.append('nombre', anexo.nombre.trim());
      cuerpo.append('tipo', 'material');
      cuerpo.append('programa', programa);
      cuerpo.append('archivo', anexo.archivo);
      await apiTramite(`/convocatorias/${convocatoriaId}/anexos`, { method: 'POST', body: cuerpo });
    }
  }

  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setError('');
    const formulario = evento.currentTarget;
    const publicar = (evento.nativeEvent as SubmitEvent).submitter?.getAttribute('value') === 'publicar';
    if (programas.length !== 1) {
      setError('Elige un programa para la convocatoria.');
      return;
    }
    const cuerpo = datosDe(formulario);
    let creada: number | undefined;
    try {
      const guardada = id
        ? await apiTramite<Convocatoria>(`/convocatorias/${id}`, { method: 'PATCH', body: JSON.stringify(cuerpo) })
        : await apiTramite<Convocatoria>('/convocatorias', { method: 'POST', body: JSON.stringify(cuerpo) });
      if (!id) creada = guardada.id;
      await subirExtras(guardada.id, formulario);
      if (publicar) {
        await apiTramite(`/convocatorias/${guardada.id}/publicar`, { method: 'POST' });
      }
      navigate('/tramite');
    } catch (causa) {
      if (creada) {
        navigate(`/tramite/convocatorias/${creada}/editar`, { replace: true, state: { error: mensajeDe(causa) } });
        return;
      }
      setError(mensajeDe(causa));
    }
  }

  async function quitarAnexo(anexoId: number) {
    if (!id) return;
    setError('');
    try {
      const actual = await apiTramite<Convocatoria>(`/convocatorias/${id}/anexos/${anexoId}`, { method: 'DELETE' });
      setFila(actual);
    } catch (causa) {
      setError(mensajeDe(causa));
    }
  }

  async function eliminar() {
    if (!id) return;
    setError('');
    try {
      await apiTramite(`/convocatorias/${id}`, { method: 'DELETE' });
      navigate('/tramite');
    } catch (causa) {
      setError(mensajeDe(causa));
    }
  }

  if (id && !fila && !error) {
    return <Marco><p className="text-[#355044]">Cargando la convocatoria.</p></Marco>;
  }

  if (fila && fila.estado !== 'borrador') {
    return (
      <Marco>
        <h1>Convocatoria publicada</h1>
        <p className="subtitle">Ya está publicada y ya no se edita.</p>
        <Link className={secundario} to={`/tramite/convocatorias/${fila.id}`}>Ver convocatoria</Link>
      </Marco>
    );
  }

  return (
    <Marco>
      <div className="fila">
        <div>
          <h1>{id ? 'Editar convocatoria' : 'Nueva convocatoria'}</h1>
          <p className="subtitle">{id ? 'En esta pantalla se modifica la convocatoria.' : 'En esta pantalla se crea la convocatoria.'} Puedes guardarla como borrador o publicarla.</p>
          {faltan.length > 0 ? <p className="aviso">Faltan datos para publicar: {faltan.join(', ')}.</p> : null}
        </div>
      </div>
      <form id="form-convocatoria" onSubmit={guardar}>
        <section className="bloque"><div className="grupo">
        <label className="campo">Título<input name="titulo" required defaultValue={fila?.titulo || ''} /></label>
        <label className="campo">Texto<textarea name="texto" defaultValue={textoConvocatoria(fila?.texto)} /></label>
        <label className="campo">Inicio de recepción<input name="vigencia_inicio" type="date" required defaultValue={fila?.vigencia_inicio || ''} /></label>
        <label className="campo">Fin de recepción<input name="vigencia_fin" type="date" required defaultValue={fila?.vigencia_fin || ''} /></label>
        </div>
        <p className="nota" style={{ margin: '12px 0' }}>Cada convocatoria es de un solo programa. Si ese programa ya tiene una, no vuelve a ofrecerse.</p>
        <div className="checks">
          {PROGRAMAS.map((programa) => {
            const tomada = ocupados.includes(programa.clave);
            return (
              <label key={programa.clave}>
                <input type="radio" name="programa" checked={programas.length === 1 && programas[0] === programa.clave} disabled={tomada} onChange={() => alternarPrograma(programa.clave)} />
                {programa.nombre}{tomada ? ' · ya tiene convocatoria' : ''}
              </label>
            );
          })}
        </div>
        <div className="documentos">
          <section className="documento">
            <h2>Documento de la convocatoria</h2>
            <input
              ref={pdfRef}
              name="pdf"
              type="file"
              accept=".pdf,application/pdf"
              className="hidden"
              onChange={(evento) => setPdfNombre(evento.target.files?.[0]?.name || '')}
            />
            <button type="button" className={secundario} onClick={() => pdfRef.current?.click()}>Subir PDF</button>
            {pdfNombre ? <p className="nota">{pdfNombre}</p> : null}
            {fila?.tiene_pdf ? <button type="button" className={secundario} onClick={() => abrirArchivo(`/api/tramite/v1/convocatorias/${fila.id}/pdf`).catch((causa) => setError(mensajeDe(causa)))}>Ver PDF actual</button> : null}
          </section>
          <section className="documento">
            <h2>Documento de reglas de negocio</h2>
            <input
              ref={reglasRef}
              name="reglas"
              type="file"
              className="hidden"
              onChange={(evento) => setReglasNombre(evento.target.files?.[0]?.name || '')}
            />
            <button type="button" className={secundario} onClick={() => reglasRef.current?.click()}>Subir documento</button>
            {reglasNombre ? <p className="nota">{reglasNombre}</p> : null}
            {fila?.tiene_reglas ? <button type="button" className={secundario} onClick={() => abrirArchivo(`/api/tramite/v1/convocatorias/${fila.id}/reglas`).catch((causa) => setError(mensajeDe(causa)))}>Ver documento actual</button> : null}
          </section>
          <section className="documento">
          <h2>Anexos</h2>
          {fila?.anexos.filter((anexo) => anexo.tipo === 'material').map((anexo) => (
            <div key={anexo.id} className="anexo-fila">
              <span>{anexo.nombre}</span>
              <button type="button" className={secundario} onClick={() => quitarAnexo(anexo.id)}>Quitar</button>
            </div>
          ))}
          {anexosNuevos.map((anexo, indice) => {
            const programaAnexo = programas.includes(anexo.programa) ? anexo.programa : programas[0] || '';
            return (
            <div key={indice} className="grupo" style={{ marginTop: 12 }}>
              <select className={campo} value={programaAnexo} onChange={(evento) => setAnexosNuevos((actual) => actual.map((item, i) => i === indice ? { ...item, tipo: 'material', programa: evento.target.value } : item))}>{PROGRAMAS.filter((programa) => programas.includes(programa.clave)).map((programa) => <option key={programa.clave} value={programa.clave}>{programa.nombre}</option>)}</select>
              <input value={anexo.nombre} placeholder="Nombre del anexo" className={campo} onChange={(evento) => {
                const copia = [...anexosNuevos];
                copia[indice] = { ...anexo, nombre: evento.target.value };
                setAnexosNuevos(copia);
              }} />
              <input type="file" className="text-sm" onChange={(evento) => {
                const copia = [...anexosNuevos];
                copia[indice] = { ...anexo, archivo: evento.target.files?.[0] || null };
                setAnexosNuevos(copia);
              }} />
            </div>
            );
          })}
          <button type="button" className={secundario} disabled={programas.length === 0} onClick={() => setAnexosNuevos([...anexosNuevos, { nombre: '', tipo: 'material', programa: programas[0] || '', archivo: null }])}>Agregar anexo</button>
          </section>
        </div>
        {error ? <p className="aviso">{error}</p> : null}
        <hr className="corte" />
        <div className="acciones">
          <button className={secundario} type="submit" value="guardar">{fila?.estado === 'publicada' ? 'Guardar cambios' : 'Guardar borrador'}</button>
          {fila?.estado !== 'publicada' ? <button className={accion} type="submit" value="publicar">Publicar</button> : null}
        </div>
        {fila?.estado === 'borrador' ? <button className={secundario} type="button" onClick={eliminar} style={{ marginTop: 16 }}>Eliminar</button> : null}
        </section>
      </form>
    </Marco>
  );
}
