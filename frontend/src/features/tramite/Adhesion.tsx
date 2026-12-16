import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { abrirArchivo, apiTramite, leerCuenta, PROGRAMAS } from './cliente';

type Pieza = { clave: string; titulo: string; documento_id: number | null; nombre: string };
type Fuera = { espera: number; no_factibles: number; sin_dictamen: number };
type Fila = {
  id: number;
  folio: string;
  nombre_solicitante: string;
  nombre_predio: string;
  programa: string;
  delegacion: string;
  es_navidad: boolean;
  plazo: string;
  hechos: string;
  adhesion: 'pendiente' | 'falta_proyecto' | 'en_expediente';
  instrumento: string;
  pide_clabe: boolean;
  banco: string;
  cuenta: string;
  clabe: string;
  piezas: Pieza[];
};
type Lista = { filas: Fila[]; fuera: Fuera };

const BANCOS = ['Afirme', 'Banca Mifel', 'Banco Azteca', 'Banco del Bajío', 'Banco del Bienestar', 'BanCoppel', 'Banorte', 'Banregio', 'BBVA México', 'Citibanamex', 'Compartamos', 'HSBC', 'Inbursa', 'Nu México', 'Santander', 'Scotiabank'];

const MARCA: Record<Fila['adhesion'], string> = {
  pendiente: 'Pendiente',
  falta_proyecto: 'Falta el proyecto técnico',
  en_expediente: 'En el expediente',
};

function mensaje(error: unknown) {
  return error instanceof Error ? error.message : 'No se pudo completar la operación';
}

function Permitido({ children }: { children: ReactNode }) {
  const cuenta = leerCuenta();
  if (!cuenta || cuenta.clase !== 'personal' || cuenta.puesto !== 'area_tecnica') return <Navigate to="/tramite" replace />;
  return <Cascaron>{children}</Cascaron>;
}

function programaDe(fila: { programa: string; es_navidad: boolean }) {
  const nombre = PROGRAMAS[fila.programa] || fila.programa;
  return fila.es_navidad ? `${nombre}, navidad` : nombre;
}

function unir(partes: string[]) {
  if (partes.length < 2) return partes[0] || '';
  return `${partes.slice(0, -1).join(', ')} y ${partes[partes.length - 1]}`;
}

function textoFuera(fuera: Fuera) {
  const total = fuera.espera + fuera.no_factibles + fuera.sin_dictamen;
  if (!total) return '';
  const partes = [
    fuera.espera ? `${fuera.espera} en espera` : '',
    fuera.no_factibles ? `${fuera.no_factibles} no factible${fuera.no_factibles === 1 ? '' : 's'}` : '',
    fuera.sin_dictamen ? `${fuera.sin_dictamen} sin los dos dictámenes` : '',
  ].filter(Boolean);
  return `En las convocatorias publicadas hay ${total} ${total === 1 ? 'solicitud que no entra' : 'solicitudes que no entran'}: ${unir(partes)}.`;
}

function notaBanco(fila: Fila) {
  if (fila.programa === 'PSA') return 'La identificación oficial ya está en el expediente. El pago es con cheque nominativo.';
  if (fila.es_navidad) return 'La identificación oficial ya está en el expediente. Este apoyo es planta y asesoría.';
  return 'La identificación oficial ya está en el expediente. El número de cuenta es el de ese banco. La CLABE tiene 18 dígitos y sirve para la transferencia. Administración y Finanzas consulta estos datos para la entrega del recurso.';
}

export function BandejaAdhesion() {
  const [lista, setLista] = useState<Lista | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    if (leerCuenta()?.puesto === 'area_tecnica') apiTramite<Lista>('/tecnica/adhesion').then(setLista).catch((causa) => setError(mensaje(causa)));
  }, []);
  const fuera = lista ? textoFuera(lista.fuera) : '';
  return <Permitido>
    <h1>Contratos pendientes</h1>
    <p className="subtitle">En esta pantalla están las personas beneficiarias cuyo contrato de adhesión sigue pendiente. Cada expediente se abre por separado y pide los archivos de su programa. Quien quedó en espera, quien no resultó factible y quien no tiene los dos dictámenes permanece fuera.</p>
    {error ? <p className="aviso">{error}</p> : null}
    {!lista && !error ? <p>Cargando contratos...</p> : null}
    {lista ? <div className="tabla" style={{ overflowX: 'auto' }}><table>
      <thead><tr><th>Folio</th><th>Persona y predio</th><th>Programa</th><th>Plazo para la firma</th><th>Adhesión</th><th></th></tr></thead>
      <tbody>
        {lista.filas.map((fila) => <tr key={fila.id}>
          <td>{fila.folio || 'Sin folio'}</td>
          <td>{fila.nombre_solicitante}<br />{fila.nombre_predio || 'Sin predio'}</td>
          <td>{programaDe(fila)}</td>
          <td>{fila.plazo}</td>
          <td><span className={fila.adhesion === 'falta_proyecto' ? 'estado no' : 'estado espera'}>{MARCA[fila.adhesion]}</span></td>
          <td><Link className={fila.adhesion === 'pendiente' ? 'btn btn-primary' : 'btn btn-outline'} style={{ margin: '8px 0' }} to={`/tramite/adhesion/${fila.id}`}>Abrir</Link></td>
        </tr>)}
      </tbody>
    </table>{lista.filas.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay contratos de adhesión pendientes.</p> : null}</div> : null}
    {fuera ? <p className="nota" style={{ marginTop: 14 }}>{fuera}</p> : null}
  </Permitido>;
}

export function SubirAdhesion() {
  const { id = '' } = useParams();
  const [fila, setFila] = useState<Fila | null>(null);
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const [elegidos, setElegidos] = useState<Record<string, string>>({});
  useEffect(() => {
    apiTramite<Fila>(`/tecnica/adhesion/${id}`).then(setFila).catch((causa) => setError(mensaje(causa)));
  }, [id]);
  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    setOcupado(true);
    try {
      setFila(await apiTramite<Fila>(`/tecnica/adhesion/${id}`, { method: 'POST', body: datos }));
      setElegidos({});
      setError('');
      formulario.reset();
    } catch (causa) {
      setError(mensaje(causa));
    } finally {
      setOcupado(false);
    }
  }
  if (!fila && !error) return <Permitido><p>Cargando contrato...</p></Permitido>;
  return <Permitido>
    <Link className="btn btn-outline" to="/tramite/adhesion">Volver</Link>
    <h1>{fila ? `${fila.nombre_solicitante} · ${fila.folio || 'Sin folio'}` : 'Contrato de adhesión'}</h1>
    <p className="subtitle">{fila?.adhesion === 'en_expediente' ? 'En esta pantalla está el contrato de adhesión de esta persona y los archivos de su programa. La firma es en la delegación. El archivo firmado queda en su expediente.' : 'En esta pantalla se sube el contrato de adhesión de esta persona y los archivos que su programa pide para elaborarlo. La firma es en la delegación. El archivo firmado queda en su expediente.'}</p>
    {error ? <p className="aviso">{error}</p> : null}
    {fila ? <section className="bloque"><p className="nota">{fila.hechos}</p></section> : null}
    {fila?.adhesion === 'falta_proyecto' ? <section className="bloque"><span className="estado no">Falta el proyecto técnico</span><p className="nota" style={{ marginTop: 12 }}>La superficie asignada es menor que la solicitada. El contrato se elabora cuando el proyecto técnico ajustado está en el expediente.</p></section> : null}
    {fila?.adhesion === 'en_expediente' ? <section className="bloque">
      <h2>Archivos de esta solicitud</h2>
      <span className="estado">En el expediente</span>
      {fila.programa === 'PSA' ? <p className="nota" style={{ marginTop: 12 }}>{fila.instrumento === 'convenio' ? 'Convenio de concertación.' : 'Contrato de adhesión.'}</p> : null}
      <div className="opciones" style={{ marginTop: 12 }}>
        {fila.piezas.map((pieza) => <div key={pieza.clave} className="campo">{pieza.titulo}
          {pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => setError(mensaje(causa)))}>{pieza.nombre || 'Ver archivo'}</button> : <span className="nota">Sin archivo</span>}
        </div>)}
      </div>
      {fila.pide_clabe ? <div className="grupo tres" style={{ marginTop: 14 }}>
        <div className="campo">Banco<span className="nota">{fila.banco}</span></div>
        <div className="campo">Número de cuenta<span className="nota">{fila.cuenta}</span></div>
        <div className="campo">CLABE<span className="nota">{fila.clabe}</span></div>
      </div> : null}
      <p className="nota" style={{ marginTop: 12 }}>{notaBanco(fila)}</p>
    </section> : null}
    {fila && (fila.adhesion === 'pendiente' || fila.adhesion === 'falta_proyecto') ? <section className="bloque">
      <h2>Archivos de esta solicitud</h2>
      <form onSubmit={guardar}>
        {fila.programa === 'PSA' ? <label className="campo" style={{ marginTop: 12 }}>Instrumento<select name="instrumento" defaultValue={fila.instrumento}><option value="adhesion">Contrato de adhesión</option><option value="convenio">Convenio de concertación</option></select></label> : null}
        <div className="opciones" style={{ marginTop: 12 }}>
          {fila.piezas.map((pieza) => <label key={pieza.clave} className="campo">{pieza.titulo}
            {elegidos[pieza.clave] ? <span className="nota">{elegidos[pieza.clave]}</span> : pieza.documento_id ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${fila.id}/archivos/${pieza.documento_id}`).catch((causa) => setError(mensaje(causa)))}>{pieza.nombre || 'Ver archivo'}</button> : <span className="nota">Sin archivo</span>}
            <input type="file" name={pieza.clave} accept="application/pdf,.pdf" onChange={(evento) => setElegidos((actual) => ({ ...actual, [pieza.clave]: evento.target.files?.[0]?.name || '' }))} />
          </label>)}
        </div>
        {fila.pide_clabe ? <div className="grupo tres" style={{ marginTop: 14 }}>
          <label className="campo">Banco<select name="banco" defaultValue={fila.banco} required><option value="">Elige el banco</option>{(fila.banco && !BANCOS.includes(fila.banco) ? [fila.banco, ...BANCOS] : BANCOS).map((banco) => <option key={banco} value={banco}>{banco}</option>)}</select></label>
          <label className="campo">Número de cuenta<input name="cuenta" defaultValue={fila.cuenta} inputMode="numeric" /></label>
          <label className="campo">CLABE<input name="clabe" defaultValue={fila.clabe} inputMode="numeric" maxLength={18} /></label>
        </div> : null}
        <p className="nota" style={{ marginTop: 12 }}>{notaBanco(fila)}</p>
        <button className="btn btn-primary" disabled={ocupado} style={{ marginTop: 16 }}>{ocupado ? 'Guardando...' : 'Guardar contrato'}</button>
      </form>
    </section> : null}
  </Permitido>;
}
