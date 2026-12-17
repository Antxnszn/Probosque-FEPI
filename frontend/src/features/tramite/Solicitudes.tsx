import { Fragment, useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { PROGRAMAS, abrirArchivo, apiTramite, leerCuenta } from './cliente';
import { DetalleCorreccion } from './Pantallas';
import { Marco } from './Convocatorias';
import { textoDesdePlano } from './especiesVisita';
import { TablaParametros } from './TablaParametros';
import { HectareasSolicitud, MedicionCampos, datosInforme, medicionInicial } from './parametrosVisita';
import { MapaPoligono } from './MapaPoligono';
import { accion, secundario } from './Cascaron';
import { clavesFueraDeRestauracion, mensajeConceptosRestauracion } from './restauracionSuperficie';
const POR_PAGINA = 5;

const MUNICIPIOS: { delegacion: string; nombres: string[] }[] = [
  { delegacion: 'Toluca', nombres: ['Almoloya de Juárez', 'Almoloya del Río', 'Atizapán', 'Calimaya', 'Capulhuac', 'Chapultepec', 'Huixquilucan', 'Joquicingo', 'Lerma', 'Metepec', 'Mexicaltzingo', 'Ocoyoacac', 'Otzolotepec', 'Rayón', 'San Antonio la Isla', 'San Mateo Atenco', 'Temoaya', 'Tenango del Valle', 'Texcalyacac', 'Tianguistenco', 'Toluca', 'Xalatlaco', 'Xonacatlán', 'Zinacantepec'] },
  { delegacion: 'Naucalpan', nombres: ['Apaxco', 'Atizapán de Zaragoza', 'Coacalco de Berriozábal', 'Coyotepec', 'Cuautitlán', 'Cuautitlán Izcalli', 'Ecatepec de Morelos', 'Huehuetoca', 'Hueypoxtla', 'Isidro Fabela', 'Jaltenco', 'Jilotzingo', 'Melchor Ocampo', 'Naucalpan de Juárez', 'Nextlalpan', 'Nicolás Romero', 'Teoloyucan', 'Tepotzotlán', 'Tequixquiac', 'Tlalnepantla de Baz', 'Tultepec', 'Tultitlán', 'Zumpango'] },
  { delegacion: 'Texcoco', nombres: ['Acolman', 'Atenco', 'Axapusco', 'Chiautla', 'Chicoloapan', 'Chiconcuac', 'Chimalhuacán', 'La Paz', 'Nezahualcóyotl', 'Nopaltepec', 'Otumba', 'Papalotla', 'San Martín de las Pirámides', 'Tecámac', 'Temascalapa', 'Teotihuacan', 'Tepetlaoxtoc', 'Texcoco', 'Tezoyuca', 'Tonanitla'] },
  { delegacion: 'Tejupilco', nombres: ['Amatepec', 'Luvianos', 'San Simón de Guerrero', 'Sultepec', 'Tejupilco', 'Temascaltepec', 'Tlatlaya'] },
  { delegacion: 'Atlacomulco', nombres: ['Acambay', 'Atlacomulco', 'El Oro', 'Ixtlahuaca', 'Jiquipilco', 'Jocotitlán', 'Morelos', 'San Felipe del Progreso', 'San José del Rincón', 'Temascalcingo'] },
  { delegacion: 'Coatepec Harinas', nombres: ['Almoloya de Alquisiras', 'Coatepec Harinas', 'Ixtapan de la Sal', 'Malinalco', 'Ocuilan', 'Tenancingo', 'Texcaltitlán', 'Tonatico', 'Villa Guerrero', 'Zacualpan', 'Zumpahuacán'] },
  { delegacion: 'Valle de Bravo', nombres: ['Amanalco', 'Donato Guerra', 'Ixtapan del Oro', 'Otzoloapan', 'Santo Tomás', 'Valle de Bravo', 'Villa de Allende', 'Villa Victoria', 'Zacazonapan'] },
  { delegacion: 'Amecameca', nombres: ['Amecameca', 'Atlautla', 'Ayapango', 'Chalco', 'Cocotitlán', 'Ecatzingo', 'Ixtapaluca', 'Juchitepec', 'Ozumba', 'Temamatla', 'Tenango del Aire', 'Tepetlixpa', 'Tlalmanalco', 'Valle de Chalco'] },
  { delegacion: 'Jilotepec', nombres: ['Aculco', 'Chapa de Mota', 'Jilotepec', 'Polotitlán', 'Soyaniquilpan de Juárez', 'Timilpan', 'Villa del Carbón'] },
];

function delegacionDe(municipio: string) {
  return MUNICIPIOS.find((grupo) => grupo.nombres.includes(municipio))?.delegacion || '';
}
const TECNICOS: Record<string, { clave: string; titulo: string; texto: string }[]> = {
  CC: [{ clave: 'registro_plantacion', titulo: 'Registro de la plantación', texto: 'Solo si es comercial maderable o navideña. Acredita que el registro ya se hizo o está en trámite.' }],
  PSA: [],
  RHF: [{ clave: 'proyecto_tecnico', titulo: 'Proyecto técnico de restauración', texto: 'En la modalidad 1 va siempre. En la modalidad 2, solo si cambió la superficie o las actividades.' }],
  PS: [{ clave: 'constancia_plantacion', titulo: 'Constancia de registro de plantación', texto: 'Solo en el concepto de Navidad.' }],
  MFS: [
    { clave: 'oficio_autorizacion', titulo: 'Oficio de autorización o documento técnico unificado', texto: 'Para estudios o certificación de manejo.' },
    { clave: 'autorizacion_centro', titulo: 'Autorización de funcionamiento', texto: 'Solo si es un centro de transformación.' },
    { clave: 'carta_abastecimiento', titulo: 'Carta de abastecimiento', texto: 'Solo si la madera viene de otros predios.' },
    { clave: 'croquis_industria', titulo: 'Croquis de la industria', texto: 'Solo para cadena de custodia.' },
    { clave: 'certificado_fsc', titulo: 'Copia del certificado vigente', texto: 'Solo en el mantenimiento del certificado.' },
  ],
};
type LineaTecnica = { clave: string; etiqueta: string; marca?: boolean; ancho?: boolean; numero?: boolean; anio?: boolean; antes?: string; detalle?: { clave: string; etiqueta: string } };
type SeccionTecnica = { titulo: string; nota?: string; notaDespues?: string; lineas: LineaTecnica[] };
const SECCIONES_TECNICAS: Record<string, SeccionTecnica[]> = {
  PSA: [{
    titulo: 'Pago por Servicios Ambientales Hidrológicos del Estado de México (PSAHEM)',
    lineas: [
      { clave: 'superficie_estatal', etiqueta: 'Superficie a incorporar a la convocatoria estatal (ha)', ancho: true, numero: true },
      { clave: 'anio_convenio', etiqueta: 'Año del convenio', anio: true, antes: 'Fondos concurrentes de PSA-CONAFOR' },
      { clave: 'superficie_conafor', etiqueta: 'Superficie del convenio (ha)', numero: true },
      { clave: 'observaciones', etiqueta: 'Observaciones', ancho: true },
    ],
    nota: 'El año y la superficie corresponden al convenio de fondos concurrentes de PSA-CONAFOR, cuando el predio ya lo tiene.',
    notaDespues: 'superficie_conafor',
  }],
  RHF: [{
    titulo: 'Restauración Hidrológico-Forestal (RHF)',
    lineas: [
      { clave: 'superficie_total', etiqueta: 'Superficie total a incorporar al programa (ha)', ancho: true },
      { clave: 'modalidad_uno', etiqueta: 'Restauración Forestal Integral. Modalidad uno (ha)' },
      { clave: 'modalidad_dos', etiqueta: 'Modalidad dos (ha)' },
      { clave: 'bosques_agua', etiqueta: 'Bosques de Agua (ha)', ancho: true },
      { clave: 'preservacion_2023', etiqueta: 'Preservación de reforestaciones establecidas 2023 (ha)' },
      { clave: 'preservacion_2024', etiqueta: '2024 (ha)' },
      { clave: 'preservacion_2025', etiqueta: '2025 (ha)' },
    ],
  }],
  PS: [
    {
      titulo: 'Plantaciones Sustentables',
      lineas: [
        { clave: 'superficie_total', etiqueta: 'Superficie total a incorporar al programa (ha)', ancho: true },
        { clave: 'comercial', etiqueta: 'Plantación Forestal Comercial Maderable y No Maderable (ha)', ancho: true },
        { clave: 'maderable', etiqueta: 'Maderable (ha)' },
        { clave: 'navideno', etiqueta: 'Navideño (ha)' },
        { clave: 'agave', etiqueta: 'Agave (ha)' },
        { clave: 'celulosico', etiqueta: 'Celulósico (ha)' },
        { clave: 'dendroenergeticos', etiqueta: 'Dendroenergéticos (ha)' },
        { clave: 'follaje', etiqueta: 'Follaje (ha)' },
        { clave: 'biocombustible', etiqueta: 'Biocombustible (ha)' },
        { clave: 'agroforestal', etiqueta: 'Agroforestal (ha)' },
        { clave: 'otros', etiqueta: 'Otros (ha)' },
      ],
    },
    {
      titulo: 'Mantenimiento de Plantaciones Forestales Comerciales en sus Conceptos de Apoyo',
      lineas: [
        { clave: 'mantenimiento_2023', etiqueta: 'Superficie 2023 (ha)' },
        { clave: 'mantenimiento_2024', etiqueta: 'Superficie 2024 (ha)' },
        { clave: 'mantenimiento_2025', etiqueta: 'Superficie 2025 (ha)' },
      ],
    },
    {
      titulo: 'Mantenimiento de Plantaciones Navideñas',
      lineas: [
        { clave: 'anio_establecimiento', etiqueta: 'Año de establecimiento' },
        { clave: 'superficie_navidad', etiqueta: 'Superficie solicitada (ha)' },
        { clave: 'otro_programa', etiqueta: 'El predio se encuentra beneficiado por otro programa federal, estatal o municipal, con el mismo propósito', marca: true, ancho: true, detalle: { clave: 'otro_programa_donde', etiqueta: 'Dónde' } },
      ],
    },
  ],
  CC: [{
    titulo: 'Capturando Carbono',
    lineas: [
      { clave: 'superficie_total', etiqueta: 'Superficie total a incorporar al programa (ha)', ancho: true, numero: true },
      { clave: 'maderable', etiqueta: 'Plantación Forestal Comercial. Maderable (ha)', numero: true, antes: 'Superficie por tipo' },
      { clave: 'navideno', etiqueta: 'Navideña (ha)', numero: true },
      { clave: 'reforestacion', etiqueta: 'Reforestación (ha)', numero: true },
    ],
  }],
  MFS: [
    {
      titulo: 'Estudios Técnicos Forestales (ETF)',
      lineas: [
        { clave: 'etf_maderable', etiqueta: 'Maderable', marca: true, ancho: true },
        { clave: 'etf_no_maderable', etiqueta: 'No maderable', marca: true, ancho: true, detalle: { clave: 'recursos_no_maderable', etiqueta: 'Recursos a aprovechar' } },
        { clave: 'etf_pmf', etiqueta: 'PMF combinado', marca: true, ancho: true, detalle: { clave: 'recursos_pmf', etiqueta: 'Recursos a aprovechar no maderables' } },
        { clave: 'etf_uma', etiqueta: 'Unidades para la Conservación de la Vida Silvestre maderables (UMA)', marca: true, ancho: true, detalle: { clave: 'recursos_uma', etiqueta: 'Recursos a aprovechar' } },
        { clave: 'etf_dtu', etiqueta: 'Documento Técnico Unificado (DTU)', marca: true, ancho: true },
        { clave: 'etf_informe', etiqueta: 'Informe preventivo', marca: true, ancho: true, detalle: { clave: 'recursos_informe', etiqueta: 'Recursos a aprovechar' } },
      ],
    },
    {
      titulo: 'Datos del Prestador de Servicios Forestales propuesto',
      lineas: [
        { clave: 'prestador_nombre', etiqueta: 'Nombre', ancho: true },
        { clave: 'registro_libro', etiqueta: 'Registro Forestal Nacional. Libro' },
        { clave: 'registro_tipo', etiqueta: 'Tipo' },
        { clave: 'registro_volumen', etiqueta: 'Volumen' },
        { clave: 'registro_numero', etiqueta: 'Número' },
        { clave: 'registro_anio', etiqueta: 'Año' },
        { clave: 'prestador_domicilio', etiqueta: 'Domicilio' },
        { clave: 'prestador_telefono', etiqueta: 'Teléfono' },
        { clave: 'prestador_correo', etiqueta: 'Correo electrónico', ancho: true },
      ],
    },
    {
      titulo: 'Certificación Internacional FSC',
      lineas: [
        { clave: 'fsc_grupal', etiqueta: 'Certificación de manejo forestal sustentable FSC de forma grupal, administrador de recursos y acompañamiento a la certificación', marca: true, ancho: true },
        { clave: 'fsc_cadena', etiqueta: 'Certificación de cadena de custodia FSC de centros de almacenamiento y de transformación de industria y acompañamiento a la certificación', marca: true, ancho: true },
        { clave: 'fsc_mantenimiento_grupal', etiqueta: 'Mantenimiento a la Certificación de manejo forestal en forma grupal', marca: true, ancho: true },
        { clave: 'fsc_mantenimiento_cadena', etiqueta: 'Mantenimiento a la Certificación para la cadena de custodia', marca: true, ancho: true },
        { clave: 'fsc_ecosistemicos', etiqueta: 'Declaración de servicios ecosistémicos', marca: true, ancho: true },
      ],
    },
  ],
};

function hectareasDe(vertices: Vertice[]) {
  if (vertices.length < 3) return null;
  const puntos = vertices.map((vertice) => ({ lng: vertice.lng, lat: vertice.lat }));
  const primero = puntos[0];
  const ultimo = puntos[puntos.length - 1];
  if (primero.lng !== ultimo.lng || primero.lat !== ultimo.lat) puntos.push({ ...primero });
  const latitud = puntos.reduce((suma, punto) => suma + punto.lat, 0) / puntos.length;
  const metrosLon = 111320 * Math.cos((latitud * Math.PI) / 180);
  const metrosLat = 111320;
  const planos = puntos.map((punto) => ({ x: punto.lng * metrosLon, y: punto.lat * metrosLat }));
  let area = 0;
  planos.forEach((punto, indice) => {
    const siguiente = planos[(indice + 1) % planos.length];
    area += punto.x * siguiente.y - siguiente.x * punto.y;
  });
  return Math.round((Math.abs(area) / 2 / 10000) * 10000) / 10000;
}

function textoHectareas(valor: number) {
  return String(valor);
}

function numeroDe(valor: string | undefined) {
  const limpio = (valor || '').trim().replace(',', '.');
  if (!limpio) return 0;
  const numero = Number(limpio);
  return Number.isFinite(numero) ? numero : Number.NaN;
}

const TIPOS_CARBONO = ['maderable', 'navideno', 'reforestacion'];

function sumaTiposCarbono(valores: Record<string, string>) {
  return TIPOS_CARBONO.reduce((suma, clave) => suma + numeroDe(valores[clave]), 0);
}

function tiposIgualesAlTotal(valores: Record<string, string>) {
  const total = numeroDe(valores.superficie_total);
  if (!valores.superficie_total?.trim() || !Number.isFinite(total)) return false;
  return Math.abs(sumaTiposCarbono(valores) - total) < 0.0001;
}

const SUPERFICIES_PSA = ['superficie_estatal', 'superficie_conafor'];

function anioConvenioValido(valor: string | undefined) {
  const texto = (valor || '').trim();
  if (!/^\d{4}$/.test(texto)) return false;
  const anio = Number(texto);
  return anio >= 1990 && anio <= 2100;
}

function superficiesPsaDentro(valores: Record<string, string>, tope: number | null) {
  return SUPERFICIES_PSA.every((clave) => {
    const texto = (valores[clave] || '').trim();
    if (!texto) return true;
    if (tope == null || !Number.isFinite(tope)) return false;
    const numero = numeroDe(texto);
    return Number.isFinite(numero) && numero >= 0 && numero <= tope + 0.00005;
  });
}

function lineasTecnicas(programa: string, valores: Record<string, string>) {
  const filas: { clave: string; etiqueta: string; valor: string }[] = [];
  (SECCIONES_TECNICAS[programa] || []).forEach((seccion) => {
    seccion.lineas.forEach((linea) => {
      const valor = (valores[linea.clave] || '').trim();
      if (linea.marca) {
        if (valor === 'si') filas.push({ clave: linea.clave, etiqueta: linea.etiqueta, valor: 'Sí' });
        const detalle = (valores[linea.detalle?.clave || ''] || '').trim();
        if (valor === 'si' && linea.detalle && detalle) filas.push({ clave: linea.detalle.clave, etiqueta: linea.detalle.etiqueta, valor: detalle });
        return;
      }
      if (valor) filas.push({ clave: linea.clave, etiqueta: linea.etiqueta, valor });
    });
  });
  return filas;
}

function DatosTecnicos({ programa, valores, onChange, notaTotal, hectareasPredio, marcar }: { programa: string; valores: Record<string, string>; onChange: (valores: Record<string, string> | ((actual: Record<string, string>) => Record<string, string>)) => void; notaTotal?: string; hectareasPredio?: number | null; marcar?: boolean }) {
  const secciones = SECCIONES_TECNICAS[programa] || [];
  const fueraDeRestauracion = programa === 'RHF' ? clavesFueraDeRestauracion(valores) : new Set<string>();
  function poner(clave: string, valor: string) {
    onChange((actual) => ({ ...actual, [clave]: valor }));
  }
  return (
    <>
      {secciones.map((seccion) => (
        <div key={seccion.titulo}>
          <div className="part-heading"><strong>{seccion.titulo}</strong></div>
          {programa === 'PSA' ? (
            <p className="field-helper">{hectareasPredio != null ? `El polígono del predio mide ${textoHectareas(hectareasPredio)} ha. Ninguna superficie de esta pantalla puede ser mayor.` : 'El polígono del predio todavía no tiene superficie. El paso anterior guarda el contorno con el que se comparan estas hectáreas.'}</p>
          ) : null}
          <div className="tecnicos">
            {seccion.lineas.map((linea) => {
              const texto = valores[linea.clave] || '';
              const superficiePsa = programa === 'PSA' && SUPERFICIES_PSA.includes(linea.clave);
              const excede = superficiePsa && texto.trim() !== '' && (hectareasPredio == null || !Number.isFinite(numeroDe(texto)) || numeroDe(texto) < 0 || numeroDe(texto) > (hectareasPredio || 0) + 0.00005);
              const fuera = fueraDeRestauracion.has(linea.clave);
              const faltaAnio = Boolean(linea.anio && marcar && !anioConvenioValido(texto));
              return (
              <Fragment key={linea.clave}>
                {linea.antes ? <p className="tecnicos-subtitulo">{linea.antes}</p> : null}
              <div className={linea.ancho ? 'ancho' : undefined}>
                {linea.marca ? (
                  <>
                    <label className="quality-option">
                      <input type="checkbox" checked={valores[linea.clave] === 'si'} onChange={() => poner(linea.clave, valores[linea.clave] === 'si' ? '' : 'si')} />
                      {linea.etiqueta}
                    </label>
                    {linea.detalle && valores[linea.clave] === 'si' ? (
                      <div className="field-group" style={{ marginTop: 10 }}>
                        <Texto etiqueta={linea.detalle.etiqueta} valor={valores[linea.detalle.clave] || ''} placeholder="" falta={Boolean(marcar && !(valores[linea.detalle.clave] || '').trim())} onChange={(valor) => poner(linea.detalle?.clave || '', valor)} />
                      </div>
                    ) : null}
                  </>
                ) : linea.anio ? (
                  <div className={faltaAnio ? 'field-group campo-falta' : 'field-group'}>
                    <label>{linea.etiqueta}</label>
                    <input type="text" inputMode="numeric" autoComplete="off" maxLength={4} placeholder="AAAA" value={texto} onChange={(evento) => poner(linea.clave, evento.target.value.replace(/\D/g, '').slice(0, 4))} />
                    <p className="field-helper">Cuatro dígitos. Ejemplo: 2024.</p>
                  </div>
                ) : (
                  <div className="field-group">
                    <Texto etiqueta={linea.etiqueta} valor={texto} placeholder="" tipo={linea.numero ? 'number' : 'text'} falta={Boolean((marcar && !texto.trim()) || excede || fuera)} onChange={(valor) => poner(linea.clave, valor)} />
                    {linea.clave === 'superficie_total' && notaTotal ? <p className="field-helper">{notaTotal}</p> : null}
                    {excede ? <p className="aviso">{hectareasPredio != null ? `Tiene que ser un número entre 0 y ${textoHectareas(hectareasPredio)} ha.` : 'Falta el polígono del predio para comparar esta superficie.'}</p> : null}
                  </div>
                )}
              </div>
              {seccion.nota && seccion.notaDespues === linea.clave ? <p className="field-helper tecnicos-nota">{seccion.nota}</p> : null}
              </Fragment>
              );
            })}
          </div>
        </div>
      ))}
    </>
  );
}
type Persona = {
  id?: number;
  papel: string;
  nombre: string;
  cargo?: string;
  tipo_identificacion: string;
  sin_domicilio: boolean;
  primer_apellido: string;
  segundo_apellido: string;
  fecha_nacimiento: string;
  sexo: string;
  estado_civil: string;
  grado_estudios: string;
  folio_identificacion: string;
  nacionalidad: string;
  entidad_nacimiento: string;
  curp: string;
  telefono_fijo: string;
  celular: string;
  correo: string;
  red_social: string;
  calle: string;
  numero_exterior: string;
  numero_interior: string;
  entre_calles: string;
  y_calle: string;
  referencia_domicilio: string;
  colonia: string;
  localidad_domicilio: string;
  municipio_domicilio: string;
  entidad_domicilio: string;
  codigo_postal: string;
};
type Refrendo = { anio: number; folio: string };
type Archivo = { id: number; clase: string; nombre: string; titulo?: string; persona_id: number | null };
type MarcaDoc = { correcto?: boolean | null; nota: string; nota_subsanacion?: string; version?: number };
type RevisionGuardada = { archivo_id: number; correcto?: boolean | null; nota?: string; titulo?: string; usuario_nombre?: string; fecha?: string; borrador?: MarcaDoc & { usuario_nombre?: string; fecha?: string }; historial?: { nota?: string; nota_subsanacion?: string; usuario_nombre?: string; fecha?: string }[] };
const PREDIO_ID = 0;
const ORDEN_JURIDICO = ['fo_pb_501_llenado', 'fo_pb_502_llenado', 'identificacion', 'curp', 'comprobante', 'tenencia', 'carta_poder', 'acta_eleccion', 'acta_predio', 'acta_constitutiva'];
const CLASES_JURIDICAS = new Set(ORDEN_JURIDICO);
export type Solicitud = {
  id: number;
  validacion_superficie?: ValidacionSuperficie | null;
  dictamen_superficie?: { superficie_factible: string | null; justificacion: string; fundamentacion: string; excepciones: string; superficie_arbolada?: string; anp_federal?: string; aprovechamiento_permitido?: string; sobreposicion?: string; puntuacion?: number; conceptos?: Record<string, string>; criterios?: Record<string, number>; zona?: string; tope?: string; precio?: string; monto?: string } | null;
  fo_pb_501_preliminar?: { id: number; nombre: string } | null;
  firma_codigo?: string;
  formatos?: { id: number; nombre: string; titulo: string }[];
  cuenta_id: number;
  cuenta_nombre?: string;
  convocatoria_id: number;
  programa: string;
  tipo: string;
  etiqueta?: string;
  grupo?: string;
  documentacion_en_probosque?: boolean;
  declaratoria_sin_litigio?: boolean;
  aviso_privacidad?: boolean;
  nombre_predio?: string;
  localidad?: string;
  programa_manejo?: boolean;
  tiene_certificado?: boolean;
  tipo_certificado?: string;
  datos_tecnicos?: Record<string, string>;
  refrendos?: Refrendo[];
  municipio: string;
  delegacion: string;
  estado: string;
  folio?: string;
  folio_propuesto?: string;
  prefolio?: string;
  entregado_en?: string | null;
  momento?: string;
  quien_recibio?: string;
  fecha_recepcion?: string | null;
  observaciones?: string;
  lugar_visita?: string;
  fecha_visita?: string | null;
  cita_visita?: { hora?: string; tecnico?: string; indicaciones?: string; responsable_nombre?: string; comprobante_id?: number; historial?: { fecha?: string; lugar?: string; comprobante_id?: number }[] } | null;
  informe_visita?: { version?: number; tecnico?: string; fecha_visita?: string | null; observaciones?: string; datos?: Record<string, string | string[] | { concepto?: string; zona?: string; densidad?: string; edad?: string; cobertura?: string }[]>; documentos?: number[] } | null;
  minuta_visita?: { id: number; nombre: string; titulo?: string } | null;
  diagnostico_visita?: { id: number; nombre: string; titulo?: string }[];
  poligono_solicitante?: { superficie_ha: string | null; vertices: { lat: number; lng: number }[] } | null;
  poligono_visita?: { superficie_ha: string | null; vertices: { lat: number; lng: number }[] } | null;
  correccion?: string;
  fecha_limite_subsanacion?: string | null;
  dictamen_juridico?: string;
  dictamen_tecnico?: string;
  revision_delegacion?: RevisionGuardada[];
  revision_juridica?: RevisionGuardada[];
  comunicaciones_subsanacion?: { archivo_id: number; titulo?: string; nota: string; fecha?: string | null }[];
  superficie_ha: number;
  tiene_poligono: boolean;
  vertices?: { lat: number; lng: number }[];
  creado_en: string | null;
  modificado_en: string | null;
  modificado_por_nombre?: string;
  personas: Persona[];
  archivos: Archivo[];
};
type ValidacionSuperficie = {
  campo_declarado: string | null; declarada: string | null; geografica: string | null;
  comprobada: string | null; diferencia: string | null; porcentaje: string | null;
  variacion: string | null; variacion_porcentual: string | null;
  resultado: 'pendiente' | 'coincidente' | 'deficit' | 'excedente' | 'no_comparable'; observaciones: string;
  responsable_id: number | null; fecha_validacion: string | null;
  responsable_nombre?: string; historial?: { comprobada: string | null; observaciones: string; fecha_validacion: string | null; responsable_nombre?: string }[];
};
type RequisitoDocumento = { clave: string; nombre: string; persona: string | null; condicion: string; obligatorio: boolean; pendiente_normativo: boolean; cargado: boolean; archivo_nombre: string | null };
export type Convocatoria = {
  id: number;
  titulo: string;
  lectura: string;
  programas: { clave: string; nombre: string }[];
  documentos: string[];
  creado_en?: string | null;
  creado_por_nombre?: string;
  modificado_en?: string | null;
  modificado_por_nombre?: string;
  estado?: string;
  vigencia_fin?: string | null;
};
type Vertice = { lat: number; lng: number };

const PAPELES: Record<string, { papel: string; etiqueta: string; organizacion?: boolean }[]> = {
  persona_fisica: [
    { papel: 'titular', etiqueta: 'Titular' },
    { papel: 'segunda', etiqueta: 'Segunda persona beneficiaria' },
  ],
  persona_juridica: [
    { papel: 'titular', etiqueta: 'Razón social', organizacion: true },
    { papel: 'apoderado', etiqueta: 'Apoderado' },
    { papel: 'segunda', etiqueta: 'Segunda persona beneficiaria' },
  ],
  nucleo_agrario: [
    { papel: 'titular', etiqueta: 'Nombre del núcleo', organizacion: true },
    { papel: 'presidencia', etiqueta: 'Presidencia del comisariado' },
    { papel: 'secretaria', etiqueta: 'Secretaría del comisariado' },
    { papel: 'tesoreria', etiqueta: 'Tesorería del comisariado' },
    { papel: 'segunda', etiqueta: 'Segunda persona beneficiaria, del comisariado' },
  ],
};
const CARTA: { papel: string; etiqueta: string }[] = [
  { papel: 'otorgante', etiqueta: 'Otorgante' },
  { papel: 'representante', etiqueta: 'Apoderado' },
  { papel: 'testigo_1', etiqueta: 'Testigo 1' },
  { papel: 'testigo_2', etiqueta: 'Testigo 2' },
];

function mensajeDe(error: unknown) {
  return error instanceof Error ? error.message : 'No se pudo completar la operación';
}

const ETIQUETAS = [
  { id: 'propietario', nombre: 'Propietario', detalle: 'Persona física', tipo: 'persona_fisica' },
  { id: 'poseedor', nombre: 'Poseedor', detalle: 'Persona física', tipo: 'persona_fisica' },
  { id: 'otro', nombre: 'Otro', detalle: 'Persona física, sin otro bloque', tipo: 'persona_fisica' },
  { id: 'sociedad', nombre: 'Sociedad', detalle: 'Persona jurídica y apoderado', tipo: 'persona_juridica' },
  { id: 'nucleo_agrario', nombre: 'Núcleo Agrario', detalle: 'Comisariado, no es sociedad', tipo: 'nucleo_agrario' },
];
const GRUPOS = [
  { id: 'mujeres_pueblos_indigenas', nombre: 'Grupos de mujeres y/o pueblos indígenas' },
  { id: 'afromexicanas', nombre: 'Personas que se autoreconocen como afromexicanas' },
  { id: 'enfermedades_cronicas', nombre: 'Personas con enfermedades crónico degenerativas' },
  { id: 'victimas', nombre: 'Víctimas u ofendidas' },
  { id: 'repatriadas', nombre: 'Repatriadas' },
  { id: 'cuidadoras', nombre: 'Mujeres cuidadoras de hijas e hijos de mujeres privadas de su libertad' },
  { id: 'ninguno', nombre: 'Ninguno' },
];
const FILAS_PERSONA = [
  { papel: 'titular', etiqueta: 'Persona solicitante / Presidente(a)' },
  { papel: 'secretaria', etiqueta: 'Secretario(a)' },
  { papel: 'tesoreria', etiqueta: 'Tesorero(a)' },
  { papel: 'segunda', etiqueta: 'Segunda persona beneficiaria' },
];

function papelesActivos(tipoPersona: string) {
  if (tipoPersona === 'nucleo_agrario') return new Set(['denominacion', 'titular', 'secretaria', 'tesoreria', 'segunda']);
  if (tipoPersona === 'persona_juridica') return new Set(['denominacion', 'titular', 'segunda']);
  return new Set(['titular', 'segunda']);
}
const PASOS = ['Refrendos', 'Solicitante', 'Predio', 'Datos técnicos', 'FO-PB-502', 'Documentos', 'Declaraciones', 'Revisión'];
const IDENTIFICACIONES = [
  { id: 'ine', nombre: 'INE' },
  { id: 'pasaporte', nombre: 'Pasaporte' },
  { id: 'otra', nombre: 'Otra oficial con fotografía' },
];
const ESTADOS_CIVILES = ['Soltero(a)', 'Casado(a)', 'Unión libre', 'Divorciado(a)', 'Viudo(a)', 'Separado(a)'];
const GRADOS_ESTUDIO = ['Sin escolaridad', 'Primaria', 'Secundaria', 'Preparatoria', 'Técnico', 'Licenciatura', 'Posgrado'];

function personasDelRegistro(tipoPersona: string, lista: Persona[]) {
  return lista.filter((persona) => {
    if (persona.papel === 'denominacion' || !papelesActivos(tipoPersona).has(persona.papel)) return false;
    if (persona.papel === 'segunda') return Boolean(persona.nombre.trim() || persona.primer_apellido.trim());
    return true;
  });
}

const EDAD_MINIMA = 18;
const MENSAJE_MENOR_DE_EDAD = `La persona debe tener ${EDAD_MINIMA} años cumplidos`;
const MENSAJE_CODIGO_INEXISTENTE = 'El código postal no existe';

type ConsultaPostal = { codigo: string; estado: 'pendiente' | 'valido' | 'inexistente' | 'omitido' };

function partesNacimiento(nacimiento: string) {
  const [anio, mes, dia] = nacimiento.trim().slice(0, 10).split('-').map(Number);
  if (!Number.isInteger(anio) || !Number.isInteger(mes) || !Number.isInteger(dia)) return null;
  const fecha = new Date(anio, mes - 1, dia);
  if (fecha.getFullYear() !== anio || fecha.getMonth() !== mes - 1 || fecha.getDate() !== dia) return null;
  return { anio, mes, dia };
}

function edadCumplida(nacimiento: string, hoy = new Date()) {
  const partes = partesNacimiento(nacimiento);
  if (!partes) return -1;
  let edad = hoy.getFullYear() - partes.anio;
  if (hoy.getMonth() + 1 < partes.mes || (hoy.getMonth() + 1 === partes.mes && hoy.getDate() < partes.dia)) edad -= 1;
  return edad;
}

function mensajeEdad(nacimiento: string, hoy = new Date()) {
  if (!partesNacimiento(nacimiento)) return '';
  if (edadCumplida(nacimiento, hoy) >= EDAD_MINIMA) return '';
  return MENSAJE_MENOR_DE_EDAD;
}

function mensajeCodigoPostal(codigo: string, consulta?: ConsultaPostal) {
  if (!consulta || consulta.codigo !== codigo.trim() || consulta.estado !== 'inexistente') return '';
  return MENSAJE_CODIGO_INEXISTENTE;
}

function codigoPostalPermiteAvanzar(codigo: string, consulta?: ConsultaPostal) {
  const limpio = codigo.trim();
  if (!/^\d{5}$/.test(limpio)) return false;
  if (!consulta || consulta.codigo !== limpio) return true;
  return consulta.estado === 'valido' || consulta.estado === 'omitido';
}

function registroCompleto(persona: Persona) {
  return Boolean(
    persona.nombre.trim()
    && persona.primer_apellido.trim()
    && persona.fecha_nacimiento
    && edadCumplida(persona.fecha_nacimiento) >= EDAD_MINIMA
    && persona.sexo.trim()
    && /^[A-Z0-9]{18}$/i.test(persona.curp.trim())
    && persona.tipo_identificacion
    && persona.folio_identificacion.trim()
    && persona.calle.trim()
    && persona.municipio_domicilio.trim()
    && /^\d{5}$/.test(persona.codigo_postal.trim()),
  );
}

function personaVacia(papel: string): Persona {
  return {
    papel, nombre: '', cargo: '', tipo_identificacion: '', sin_domicilio: false,
    primer_apellido: '', segundo_apellido: '', fecha_nacimiento: '', sexo: '', estado_civil: '',
    grado_estudios: '', folio_identificacion: '', nacionalidad: '', entidad_nacimiento: '', curp: '',
    telefono_fijo: '', celular: '', correo: '', red_social: '', calle: '', numero_exterior: '',
    numero_interior: '', entre_calles: '', y_calle: '', referencia_domicilio: '', colonia: '', localidad_domicilio: '',
    municipio_domicilio: '', entidad_domicilio: '', codigo_postal: '',
  };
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

function esDictamen(puesto?: string | null) {
  return puesto === 'unidad_juridica' || puesto === 'area_tecnica' || puesto === 'comite';
}

function etiquetaEstado(estado: string) {
  if (estado === 'recibida') return 'Recibida';
  if (estado === 'enviada') return 'Enviada';
  if (estado === 'borrador') return 'Borrador';
  if (estado === 'subsanacion') return 'En corrección';
  if (estado === 'dictaminada_juridico') return 'Dictamen jurídico';
  if (estado === 'dictaminada_tecnico') return 'Dictamen técnico';
  if (estado === 'resuelta') return 'Resuelta';
  if (estado === 'formalizada') return 'Formalizada';
  if (estado === 'seguimiento') return 'Seguimiento';
  if (estado === 'cerrada') return 'Cerrada';
  if (estado === 'archivada') return 'Archivada';
  return estado;
}

function textoTecnico(fila: Solicitud) {
  if (fila.dictamen_tecnico === 'factible') return 'Factible';
  if (fila.dictamen_tecnico === 'no_factible') return 'No factible';
  if (fila.dictamen_juridico === 'no_procedente') return 'No procedente';
  return 'Sin dictamen';
}

function estadoBandeja(fila: Solicitud, puesto?: string | null) {
  if (puesto === 'delegacion') {
    if (fila.estado === 'enviada') return 'En espera';
    if (fila.estado === 'subsanacion') return 'No aprobado';
    if (fila.estado === 'recibida') return 'Aprobado';
  }
  if (puesto === 'unidad_juridica') {
    if (fila.dictamen_juridico === 'procedente') return 'Aprobado';
    if (fila.dictamen_juridico === 'no_procedente') return 'No aprobado';
    if (fila.estado === 'recibida' && !fila.dictamen_juridico) return 'En espera';
  }
  return etiquetaEstado(fila.estado);
}

function filtrosBandeja(puesto?: string | null) {
  if (puesto === 'delegacion' || puesto === 'unidad_juridica') return ['En espera', 'Aprobado', 'No aprobado'];
  return [];
}

function nombreSolicitante(fila: Solicitud) {
  const titular = fila.personas.find((persona) => persona.papel === 'titular' && persona.nombre.trim())
    || fila.personas.find((persona) => persona.papel === 'denominacion' && persona.nombre.trim());
  if (!titular) return '—';
  return [titular.nombre, titular.primer_apellido, titular.segundo_apellido].map((parte) => parte.trim()).filter(Boolean).join(' ') || '—';
}

export function TablaSolicitudes({ encabezado, texto }: { encabezado: string; texto: string }) {
  const [filas, setFilas] = useState<Solicitud[]>([]);
  const [pagina, setPagina] = useState(0);
  const [filtro, setFiltro] = useState('Todas');
  const [error, setError] = useState('');
  const [convocatorias, setConvocatorias] = useState<Convocatoria[]>([]);
  const [criterios, setCriterios] = useState<Record<string, string>>({});
  const cuenta = leerCuenta();
  const auditoria = cuenta?.puesto === 'super_admin';
  const dictamen = esDictamen(cuenta?.puesto);
  const filtros = filtrosBandeja(cuenta?.puesto);
  const filtrosAvanzados = cuenta?.puesto === 'coordinacion_delegaciones';
  const visita = (fila: Solicitud) => fila.cita_visita?.comprobante_id ? 'Programada' : fila.programa === 'MFS' ? 'No aplica' : fila.fecha_visita ? 'Antecedente de recepción' : 'Sin programar';
  const valores = (fila: Solicitud): Record<string, string> => ({
    delegacion: fila.delegacion || '', programa: fila.programa || '', convocatoria: String(fila.convocatoria_id || ''), municipio: fila.municipio || '', estado: fila.estado,
    juridico: fila.dictamen_juridico || 'sin_dictamen', tecnico: fila.dictamen_tecnico ? 'dictaminado' : 'no_dictaminado', resultado: fila.dictamen_tecnico || 'sin_dictamen', visita: visita(fila),
  });
  const normalizar = (valor: string) => valor.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const activas = filas.filter((fila) => {
    if (filtro !== 'Todas' && estadoBandeja(fila, cuenta?.puesto) !== filtro) return false;
    if (!filtrosAvanzados) return true;
    const actuales = valores(fila);
    if (Object.entries(criterios).some(([clave, valor]) => clave !== 'busqueda' && valor && actuales[clave] !== valor)) return false;
    const busqueda = normalizar(criterios.busqueda || '').trim();
    return !busqueda || normalizar([fila.folio, fila.prefolio, nombreSolicitante(fila), fila.nombre_predio].filter(Boolean).join(' ')).includes(busqueda);
  });

  useEffect(() => {
    apiTramite<Solicitud[]>('/solicitudes').then(setFilas).catch((causa) => setError(mensajeDe(causa)));
    if (filtrosAvanzados) apiTramite<Convocatoria[]>('/convocatorias').then(setConvocatorias).catch(() => {});
  }, []);

  const inicio = Math.min(pagina, Math.max(0, Math.ceil(activas.length / POR_PAGINA) - 1)) * POR_PAGINA;
  const visibles = activas.slice(inicio, inicio + POR_PAGINA);

  return (
    <section className="space-y-4">
      {encabezado || texto ? (
        <div>
          {encabezado ? <h2 className="font-['Outfit',sans-serif] text-2xl font-light">{encabezado}</h2> : null}
          {texto ? <p className="text-sm text-[#355044]">{texto}</p> : null}
        </div>
      ) : null}
      {error ? <p className="text-[#E0643A]">{error}</p> : null}
      {filtrosAvanzados ? (
        <div className="space-y-3" role="search" aria-label="Filtros de solicitudes">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <label>Búsqueda<input className="w-full" value={criterios.busqueda || ''} placeholder="Folio, prefolio, solicitante o predio" onChange={(e) => { setCriterios({ ...criterios, busqueda: e.target.value }); setPagina(0); }} /></label>
            {([
              ['delegacion', 'Delegación Regional'], ['programa', 'Programa'], ['convocatoria', 'Convocatoria'],
              ['estado', 'Estado administrativo'], ['juridico', 'Dictamen jurídico'],
              ['tecnico', 'Estado del dictamen técnico'], ['resultado', 'Resultado del dictamen técnico'],
            ] as string[][]).map(([clave, etiqueta]) => {
              const opciones = [...new Set(filas.map((fila) => valores(fila)[clave]).filter(Boolean))].sort();
              const titulo = (valor: string) => clave === 'programa' ? (PROGRAMAS[valor] || valor) : clave === 'convocatoria' ? (convocatorias.find((item) => String(item.id) === valor)?.titulo || `Convocatoria ${valor}`) : clave === 'estado' ? etiquetaEstado(valor) : ({ sin_dictamen: 'Sin dictamen', procedente: 'Procedente', no_procedente: 'No procedente', dictaminado: 'Dictaminado', no_dictaminado: 'No dictaminado', factible: 'Factible', no_factible: 'No factible' } as Record<string, string>)[valor] || valor;
              return <label key={clave}>{etiqueta}<select aria-label={etiqueta} className="w-full" value={criterios[clave] || ''} onChange={(e) => { setCriterios({ ...criterios, [clave]: e.target.value }); setPagina(0); }}><option value="">Todos</option>{opciones.map((valor) => <option key={valor} value={valor}>{titulo(valor)}</option>)}</select></label>;
            })}
          </div>
          <div className="acciones"><span aria-live="polite">{activas.length} {activas.length === 1 ? 'resultado' : 'resultados'}</span><button type="button" className={secundario} onClick={() => { setCriterios({}); setPagina(0); }}>Limpiar filtros</button></div>
        </div>
      ) : null}
      {filas.length > 0 && filtros.length > 0 ? (
        <div className="acciones" role="group" aria-label="Filtrar por estado">
          {['Todas', ...filtros].map((nombre) => {
            const cantidad = nombre === 'Todas' ? filas.length : filas.filter((fila) => estadoBandeja(fila, cuenta?.puesto) === nombre).length;
            return (
              <button key={nombre} type="button" className={filtro === nombre ? accion : secundario} onClick={() => { setFiltro(nombre); setPagina(0); }}>
                {nombre} ({cantidad})
              </button>
            );
          })}
        </div>
      ) : null}
      {filas.length === 0 ? <p className="text-[#355044]">Todavía no hay solicitudes en esta bandeja.</p> : null}
      {filas.length > 0 && activas.length === 0 ? <p className="text-[#355044]">No hay solicitudes que coincidan con los filtros.</p> : null}
      {activas.length > 0 ? (
        <div className="tabla">
          <table>
            <thead>
              <tr className="border-b border-[#6B8B78]/40 text-[#355044]">
                <th className="px-3 py-3 font-medium">Solicitante</th>
                <th className="px-3 py-3 font-medium">Predio</th>
                <th className="px-3 py-3 font-medium">Programa</th>
                <th className="px-3 py-3 font-medium">Municipio</th>
                <th className="px-3 py-3 font-medium">Delegación</th>
                <th className="px-3 py-3 font-medium">Estado</th>
                {cuenta?.puesto === 'area_tecnica' ? <><th className="px-3 py-3 font-medium">Dictamen técnico</th><th className="px-3 py-3 font-medium">Resultado técnico</th></> : null}
                <th className="px-3 py-3 font-medium">{dictamen ? 'Folio' : 'Prefolio'}</th>
                <th className="px-3 py-3 font-medium">Modificación / entrega</th>
                {auditoria ? <th className="px-3 py-3 font-medium">Quién y cuándo</th> : null}
                <th className="px-3 py-3 font-medium" />
              </tr>
            </thead>
            <tbody>
              {visibles.map((fila) => (
                <tr key={fila.id} className="border-b border-[#6B8B78]/20">
                  <td className="px-3 py-4 font-medium">{nombreSolicitante(fila)}</td>
                  <td className="px-3 py-4">{fila.nombre_predio || `Solicitud ${fila.id}`}</td>
                  <td className="px-3 py-4">{PROGRAMAS[fila.programa] || fila.programa}</td>
                  <td className="px-3 py-4">{fila.municipio}</td>
                  <td className="px-3 py-4">{fila.delegacion}</td>
                  <td className="px-3 py-4">{estadoBandeja(fila, cuenta?.puesto)}</td>
                  {cuenta?.puesto === 'area_tecnica' ? <><td className="px-3 py-4">{fila.dictamen_tecnico ? 'Dictaminado' : 'No dictaminado'}</td><td className="px-3 py-4">{fila.dictamen_tecnico ? textoTecnico(fila) : '—'}</td></> : null}
                  <td className="px-3 py-4">{dictamen ? (fila.folio || 'Sin folio') : (fila.prefolio || 'Sin prefolio')}</td>
                  <td className="px-3 py-4">{fila.momento || '—'}</td>
                  {auditoria ? (
                    <td className="px-3 py-4 text-[#355044]">
                      {fila.cuenta_nombre || 'Sin nombre'} · {fila.modificado_en || fila.creado_en || ''}
                    </td>
                  ) : null}
                  <td className="px-3 py-4">
                    <Link className={secundario} to={`/tramite/solicitudes/${fila.id}`}>{cuenta?.puesto === 'area_tecnica' && fila.dictamen_juridico === 'procedente' && !fila.dictamen_tecnico ? 'Dictaminar' : 'Ver'}</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Paginador pagina={pagina} total={activas.length} onPagina={setPagina} />
        </div>
      ) : null}
    </section>
  );
}

export function TablaConvocatoriasAuditoria() {
  const [filas, setFilas] = useState<Convocatoria[]>([]);
  const [pagina, setPagina] = useState(0);
  const [error, setError] = useState('');

  useEffect(() => {
    apiTramite<Convocatoria[]>('/convocatorias').then(setFilas).catch((causa) => setError(mensajeDe(causa)));
  }, []);

  const inicio = Math.min(pagina, Math.max(0, Math.ceil(filas.length / POR_PAGINA) - 1)) * POR_PAGINA;
  const visibles = filas.slice(inicio, inicio + POR_PAGINA);

  return (
    <section className="space-y-4">
      <div>
        <h2 className="font-['Outfit',sans-serif] text-2xl font-light">Convocatorias</h2>
        <p className="text-sm text-[#355044]">Consulta. Desde aquí no se publica ni se edita.</p>
      </div>
      {error ? <p className="text-[#E0643A]">{error}</p> : null}
      {filas.length === 0 ? <p className="text-[#355044]">Todavía no hay convocatorias.</p> : null}
      {filas.length > 0 ? (
        <div className="tabla">
          <table>
            <thead>
              <tr className="border-b border-[#6B8B78]/40 text-[#355044]">
                <th className="px-3 py-3 font-medium">Título</th>
                <th className="px-3 py-3 font-medium">Lectura</th>
                <th className="px-3 py-3 font-medium">Creó</th>
                <th className="px-3 py-3 font-medium">Último cambio</th>
                <th className="px-3 py-3 font-medium" />
              </tr>
            </thead>
            <tbody>
              {visibles.map((fila) => (
                <tr key={fila.id} className="border-b border-[#6B8B78]/20">
                  <td className="px-3 py-4 font-medium">{fila.titulo}</td>
                  <td className="px-3 py-4">{fila.lectura}</td>
                  <td className="px-3 py-4">{fila.creado_por_nombre || 'Sin registro'} · {fila.creado_en || ''}</td>
                  <td className="px-3 py-4">{fila.modificado_por_nombre || 'Sin registro'} · {fila.modificado_en || ''}</td>
                  <td className="px-3 py-4"><Link className={secundario} to={`/tramite/convocatorias/${fila.id}`}>Ver</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
          <Paginador pagina={pagina} total={filas.length} onPagina={setPagina} />
        </div>
      ) : null}
    </section>
  );
}

function verticesDeShp(buffer: ArrayBuffer) {
  const vista = new DataView(buffer);
  if (vista.byteLength < 156 || vista.getInt32(0, false) !== 9994) throw new Error('El .shp no es un shapefile');
  const tipo = vista.getInt32(108, true);
  if (tipo !== 5 && tipo !== 15 && tipo !== 25) throw new Error('El shapefile tiene que ser un polígono');
  const partes = vista.getInt32(144, true);
  const total = vista.getInt32(148, true);
  if (partes < 1 || total < 4) throw new Error('El shapefile no trae un polígono');
  const corte = partes > 1 ? vista.getInt32(156, true) : total;
  const inicio = 152 + partes * 4;
  const puntos: Vertice[] = [];
  for (let indice = 0; indice < corte; indice += 1) {
    const base = inicio + indice * 16;
    puntos.push({ lng: vista.getFloat64(base, true), lat: vista.getFloat64(base + 8, true) });
  }
  if (puntos.length > 1 && puntos[0].lat === puntos[puntos.length - 1].lat && puntos[0].lng === puntos[puntos.length - 1].lng) puntos.pop();
  if (puntos.length < 3) throw new Error('El shapefile no trae un polígono');
  if (puntos.some((punto) => punto.lng < -180 || punto.lng > 180 || punto.lat < -90 || punto.lat > 90)) {
    throw new Error('El predio tiene que venir en coordenadas geográficas, en grados');
  }
  return puntos;
}

function BotonShapefile({
  partes,
  onPartes,
  onVertices,
  onError,
}: {
  partes: { shp?: File; shx?: File; dbf?: File };
  onPartes: (partes: { shp?: File; shx?: File; dbf?: File }) => void;
  onVertices: (vertices: Vertice[]) => void;
  onError: (mensaje: string) => void;
}) {
  const ref = useRef<HTMLInputElement>(null);
  async function elegir(lista: FileList | null) {
    const siguientes = { ...partes };
    Array.from(lista || []).forEach((archivo) => {
      const nombre = archivo.name.toLowerCase();
      if (nombre.endsWith('.shp')) siguientes.shp = archivo;
      else if (nombre.endsWith('.shx')) siguientes.shx = archivo;
      else if (nombre.endsWith('.dbf')) siguientes.dbf = archivo;
    });
    onPartes(siguientes);
    if (!siguientes.shp || !siguientes.shx || !siguientes.dbf) return;
    try {
      onVertices(verticesDeShp(await siguientes.shp.arrayBuffer()));
      onError('');
    } catch (error) {
      onError(error instanceof Error ? error.message : 'No se pudo leer el shapefile');
    }
  }
  const elegidos = [partes.shp, partes.shx, partes.dbf].flatMap((archivo) => (archivo ? [archivo.name] : []));
  return (
    <div className="flex flex-wrap items-center gap-3">
      <input ref={ref} type="file" multiple accept=".shp,.shx,.dbf" className="hidden" onChange={(evento) => elegir(evento.target.files)} />
      <button type="button" className="btn btn-outline" onClick={() => ref.current?.click()}>Subir .shp .shx .dbf</button>
      <span className="text-sm text-[#355044]">{elegidos.length ? elegidos.join(', ') : 'Sin shapefile'}</span>
    </div>
  );
}

function Texto({
  etiqueta,
  valor,
  placeholder,
  requerido,
  tipo = 'text',
  bloqueado,
  falta,
  onChange,
}: {
  etiqueta: string;
  valor: string;
  placeholder: string;
  requerido?: boolean;
  tipo?: string;
  bloqueado?: boolean;
  falta?: boolean;
  onChange: (valor: string) => void;
}) {
  return (
    <div className={falta && !bloqueado ? 'campo-falta' : undefined}>
      <label>{etiqueta}{requerido ? <span className="required"> *</span> : null}</label>
      <input type={tipo} inputMode={tipo === 'number' ? 'decimal' : undefined} min={tipo === 'number' ? '0' : undefined} step={tipo === 'number' ? 'any' : undefined} value={bloqueado ? '' : valor} placeholder={placeholder} disabled={bloqueado} onChange={(evento) => onChange(evento.target.value)} />
    </div>
  );
}

function FilaDoc({
  titulo,
  texto,
  clave,
  archivos,
  guardado,
  onArchivo,
  requerido,
  falta,
}: {
  titulo: string;
  texto: string;
  clave: string;
  archivos: Record<string, File | null>;
  guardado?: string;
  onArchivo: (clave: string, archivo: File | null) => void;
  requerido?: boolean;
  falta?: boolean;
}) {
  const archivo = archivos[clave] || null;
  const nombre = archivo?.name || guardado || '';
  return (
    <div className={falta ? 'doc-row campo-falta' : 'doc-row'}>
      <input className="doc-check" type="checkbox" checked={Boolean(nombre)} readOnly aria-label={titulo} />
      <label className="doc-label">{titulo}{requerido ? <span className="required"> *</span> : null}<small>{texto}</small></label>
      <div className="doc-upload">
        <label className="upload-btn">
          Seleccionar archivo
          <input type="file" accept=".pdf,application/pdf" onChange={(evento) => onArchivo(clave, evento.target.files?.[0] || null)} />
        </label>
      </div>
      <span className={nombre ? 'doc-status filled' : 'doc-status'}>{nombre || 'Sin archivo'}</span>
    </div>
  );
}

function IconoDocumento() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M7 3h7l5 5v13H7z" />
      <path d="M14 3v5h5M9 13h6M9 17h6" />
    </svg>
  );
}

function Marca({ listo }: { listo: boolean }) {
  return listo ? (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" aria-label="Completado"><path d="m5 12 4 4L19 6" /></svg>
  ) : null;
}

export function FormularioSolicitud() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const [solicitud, setSolicitud] = useState<Solicitud | null>(null);
  const [convocatoria, setConvocatoria] = useState<Convocatoria | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const cargar = async () => {
      if (id) {
        const fila = await apiTramite<Solicitud>(`/solicitudes/${id}`);
        setSolicitud(fila);
        setConvocatoria(await apiTramite<Convocatoria>(`/convocatorias/${fila.convocatoria_id}`));
        return;
      }
      const convocatoriaId = params.get('convocatoria');
      if (!convocatoriaId) throw new Error('Abre la solicitud desde el botón Aplicar de una convocatoria');
      setConvocatoria(await apiTramite<Convocatoria>(`/convocatorias/${convocatoriaId}`));
    };
    cargar().catch((causa) => setError(mensajeDe(causa)));
  }, [id, params]);

  const convocatoriaActual = convocatoria && (id ? solicitud?.id === Number(id) && convocatoria.id === solicitud.convocatoria_id : convocatoria.id === Number(params.get('convocatoria'))) ? convocatoria : null;
  const clavesPrograma = convocatoriaActual?.programas.map((item) => item.clave) || [];
  const claveUrl = params.get('programa') || '';
  const programaActual = id ? (solicitud?.id === Number(id) ? solicitud.programa : '') : (clavesPrograma.includes(claveUrl) ? claveUrl : clavesPrograma.length === 1 ? clavesPrograma[0] : '');

  return (
    <Marco ancho="max-w-4xl" programa={programaActual}>
      {error ? <p className="text-[#E0643A]">{error}</p> : null}
      {!error && !convocatoria ? <p className="text-[#355044]">Cargando la solicitud.</p> : null}
      {convocatoria ? <Editor key={`${id || 'nueva'}-${solicitud?.modificado_en || ''}`} solicitud={solicitud} convocatoria={convocatoria} programaUrl={params.get('programa') || ''} onCambio={setSolicitud} /> : null}
    </Marco>
  );
}

function Editor({ solicitud, convocatoria, programaUrl, onCambio }: { solicitud: Solicitud | null; convocatoria: Convocatoria; programaUrl: string; onCambio: (fila: Solicitud) => void }) {
  const cuenta = leerCuenta();
  const propia = cuenta?.clase === 'solicitante' && (!solicitud || solicitud.cuenta_id === cuenta.id);
  const enCorreccion = solicitud?.estado === 'subsanacion';
  const editable = propia && (!solicitud || solicitud.estado === 'borrador' || enCorreccion) && (enCorreccion || convocatoria.lectura === 'Recepción abierta');
  const claves = convocatoria.programas.map((item) => item.clave);
  const programa = solicitud?.programa || (claves.includes(programaUrl) ? programaUrl : '') || (claves.length === 1 ? claves[0] : '');
  const [tipo, setTipo] = useState(solicitud?.tipo || 'persona_fisica');
  const [municipio, setMunicipio] = useState(solicitud?.municipio || '');
  const [delegacion, setDelegacion] = useState(delegacionDe(solicitud?.municipio || '') || solicitud?.delegacion || 'Toluca');
  const [paso, setPaso] = useState(() => new URLSearchParams(window.location.search).get('paso') === 'documentos' ? 5 : 0);
  const [marcarFaltantes, setMarcarFaltantes] = useState(false);
  const [etiqueta, setEtiqueta] = useState(solicitud?.etiqueta || 'propietario');
  const [grupos, setGrupos] = useState<string[]>(() => (solicitud?.grupo || '').split(',').filter(Boolean));
  const [nombrePredio, setNombrePredio] = useState(solicitud?.nombre_predio || '');
  const [localidad, setLocalidad] = useState(solicitud?.localidad || '');
  const [programaManejo, setProgramaManejo] = useState(Boolean(solicitud?.programa_manejo));
  const [tieneCertificado, setTieneCertificado] = useState(Boolean(solicitud?.tiene_certificado) || Boolean((solicitud?.tipo_certificado || '').trim()));
  const [tipoCertificado, setTipoCertificado] = useState(solicitud?.tipo_certificado || '');
  const [datosTecnicos, setDatosTecnicos] = useState<Record<string, string>>(() => ({ ...(solicitud?.datos_tecnicos || {}) }));
  const [documentacion, setDocumentacion] = useState(Boolean(solicitud?.documentacion_en_probosque));
  const [declaratoria, setDeclaratoria] = useState(Boolean(solicitud?.declaratoria_sin_litigio));
  const [aviso, setAviso] = useState(Boolean(solicitud?.aviso_privacidad));
  const [tieneRefrendo, setTieneRefrendo] = useState(() => Boolean(solicitud?.refrendos?.some((item) => item.folio.trim())));
  const [folioRefrendo, setFolioRefrendo] = useState(() => (solicitud?.refrendos || []).map((item) => item.folio.trim()).filter(Boolean).join(', '));
  const [personas, setPersonas] = useState<Persona[]>(() => personasIniciales(solicitud));
  const [representacion, setRepresentacion] = useState(() => Boolean(solicitud?.personas.some((persona) => CARTA.some((item) => item.papel === persona.papel))));
  const [archivos, setArchivos] = useState<Record<string, File | null>>({});
  const [requisitos, setRequisitos] = useState<RequisitoDocumento[]>([]);
  const [errorRequisitos, setErrorRequisitos] = useState('');
  const [vertices, setVertices] = useState<Vertice[]>(() => solicitud?.vertices || []);
  const firmaPoligono = useRef<string | null>(null);
  const firmaDomicilio = useRef<string | null>(null);
  const [partes, setPartes] = useState<{ shp?: File; shx?: File; dbf?: File }>({});
  const [colonias, setColonias] = useState<Record<string, string[]>>({});
  const [consultasPostales, setConsultasPostales] = useState<Record<string, ConsultaPostal>>({});
  const codigoVigente = useRef<Record<string, string>>({});
  const [marcas, setMarcas] = useState<Record<number, MarcaDoc>>(() => {
    const lista = cuenta?.puesto === 'delegacion' ? solicitud?.revision_delegacion : cuenta?.puesto === 'unidad_juridica' ? solicitud?.revision_juridica : [];
    return Object.fromEntries((lista || []).map((item) => [item.archivo_id, item.borrador || { correcto: item.correcto, nota: item.nota || '', version: 0 }]));
  });
  const revisar = (cuenta?.puesto === 'delegacion' && solicitud?.estado === 'enviada') || (cuenta?.puesto === 'unidad_juridica' && solicitud?.estado === 'recibida');
  function ponerMarca(archivoId: number, correcto: boolean) {
    setMarcas((actual) => ({ ...actual, [archivoId]: { ...actual[archivoId], correcto, nota: actual[archivoId]?.nota || '' } }));
  }
  function ponerNota(archivoId: number, nota: string) {
    setMarcas((actual) => ({ ...actual, [archivoId]: { ...actual[archivoId], nota, nota_subsanacion: nota } }));
  }
  async function guardarRevision() {
    if (!solicitud) return;
    try {
      const permitidos = cuenta?.puesto === 'unidad_juridica' ? new Set(papelesJuridicos(solicitud).map((archivo) => archivo.id)) : null;
      const documentos = Object.entries(marcas).filter(([id]) => !permitidos || permitidos.has(Number(id))).map(([id, marca]) => ({ archivo_id: Number(id), correcto: marca.correcto ?? null, nota: marca.nota || '', nota_subsanacion: marca.nota_subsanacion || '', version: marca.version || 0 }));
      const fila = await apiTramite<Solicitud>(`/solicitudes/${solicitud.id}/revision-documental/borrador`, { method: 'PUT', body: JSON.stringify({ documentos }) });
      onCambio(fila);
      const lista = cuenta?.puesto === 'delegacion' ? fila.revision_delegacion : fila.revision_juridica;
      setMarcas(Object.fromEntries((lista || []).filter((item) => item.borrador).map((item) => [item.archivo_id, item.borrador!])));
      setError('Borrador de revisión guardado.');
    } catch (causa) { setError(mensajeDe(causa)); }
  }
  const [error, setError] = useState(() => {
    const previo = sessionStorage.getItem('fepi_solicitud_aviso');
    if (!previo) return '';
    sessionStorage.removeItem('fepi_solicitud_aviso');
    return previo;
  });
  const [ocupado, setOcupado] = useState(false);

  useEffect(() => {
    if (!editable || !programa) return;
    let activa = true;
    const temporizador = window.setTimeout(() => {
      const personasActivas = personas.filter((p) => (papelesActivos(tipo).has(p.papel) || (representacion && CARTA.some((item) => item.papel === p.papel))) && p.nombre.trim());
      apiTramite<RequisitoDocumento[]>('/solicitudes/requisitos-documentales', {
        method: 'POST', body: JSON.stringify({ solicitud_id: solicitud?.id || null, solicitud: {
          convocatoria_id: convocatoria.id, programa, tipo, datos_tecnicos: { ...datosTecnicos, carta_poder_activa: representacion ? 'si' : 'no' },
          documentacion_en_probosque: documentacion, personas: personasActivas,
        } }),
      }).then((filas) => { if (activa) { setRequisitos(filas); setErrorRequisitos(''); } })
        .catch((causa) => { if (activa) { setRequisitos([]); setErrorRequisitos(mensajeDe(causa)); } });
    }, 300);
    return () => { activa = false; window.clearTimeout(temporizador); };
  }, [editable, programa, tipo, personas, datosTecnicos, documentacion, representacion, solicitud?.id, convocatoria.id]);

  useEffect(() => {
    const hectareas = hectareasDe(vertices);
    const firma = vertices.map((punto) => `${punto.lng},${punto.lat}`).join('|');
    const primera = firmaPoligono.current === null;
    const cambio = firma !== firmaPoligono.current;
    firmaPoligono.current = firma;
    if (hectareas == null) return;
    const texto = textoHectareas(hectareas);
    setDatosTecnicos((actual) => {
      const vigente = (actual.superficie_total || '').trim();
      if (primera && vigente) return actual;
      if (!primera && !cambio) return actual;
      if (vigente === texto) return actual;
      return { ...actual, superficie_total: texto };
    });
  }, [vertices]);

  useEffect(() => {
    const firma = `${municipio}|${localidad}`;
    const primera = firmaDomicilio.current === null;
    const cambio = firma !== firmaDomicilio.current;
    firmaDomicilio.current = firma;
    setPersonas((lista) => lista.map((persona) => {
      if (persona.papel === 'denominacion' || !papelesActivos(tipo).has(persona.papel)) return persona;
      const reescribir = !primera && cambio;
      return {
        ...persona,
        municipio_domicilio: persona.municipio_domicilio.trim() && !reescribir ? persona.municipio_domicilio : (municipio || persona.municipio_domicilio),
        localidad_domicilio: persona.localidad_domicilio.trim() && !reescribir ? persona.localidad_domicilio : (localidad || persona.localidad_domicilio),
        entidad_domicilio: persona.entidad_domicilio.trim() ? persona.entidad_domicilio : 'Estado de México',
      };
    }));
  }, [municipio, localidad, tipo]);

  function alternarGrupo(id: string) {
    setGrupos((actual) => {
      if (id === 'ninguno') return actual.includes('ninguno') ? [] : ['ninguno'];
      const sinEste = actual.filter((item) => item !== 'ninguno' && item !== id);
      return actual.includes(id) ? sinEste : [...sinEste, id];
    });
  }

  async function completarCodigoPostal(papel: string, persona: Persona) {
    const codigo = persona.codigo_postal.trim();
    codigoVigente.current[papel] = codigo;
    if (!/^\d{5}$/.test(codigo)) {
      setConsultasPostales((actual) => {
        if (!actual[papel]) return actual;
        const siguiente = { ...actual };
        delete siguiente[papel];
        return siguiente;
      });
      return;
    }
    setConsultasPostales((actual) => ({ ...actual, [papel]: { codigo, estado: 'pendiente' } }));
    try {
      const datos = await apiTramite<{ estado: string; municipio: string; ciudad: string; asentamientos: { nombre: string }[] }>(`/catalogos/codigo-postal/${codigo}`);
      if (codigoVigente.current[papel] !== codigo) return;
      setConsultasPostales((actual) => ({ ...actual, [papel]: { codigo, estado: 'valido' } }));
      setColonias((actual) => ({ ...actual, [papel]: datos.asentamientos.map((item) => item.nombre) }));
      actualizar(papel, {
        ...persona,
        entidad_domicilio: datos.estado,
        municipio_domicilio: datos.municipio,
        localidad_domicilio: datos.ciudad || persona.localidad_domicilio,
        colonia: datos.asentamientos.length === 1 ? datos.asentamientos[0].nombre : persona.colonia,
      });
    } catch (causa) {
      if (codigoVigente.current[papel] !== codigo) return;
      setColonias((actual) => ({ ...actual, [papel]: [] }));
      const mensaje = causa instanceof Error ? causa.message : '';
      const estado = mensaje === MENSAJE_CODIGO_INEXISTENTE ? 'inexistente' : 'omitido';
      setConsultasPostales((actual) => ({ ...actual, [papel]: { codigo, estado } }));
    }
  }

  function actualizar(papel: string, persona: Persona) {
    setPersonas((lista) => lista.map((item) => (item.papel === papel ? persona : item)));
  }

  async function guardar(enviar: boolean) {
    setError('');
    setOcupado(true);
    const cuerpo = {
      convocatoria_id: convocatoria.id,
      programa,
      tipo,
      municipio,
      delegacion,
      etiqueta,
      grupo: grupos.join(','),
      documentacion_en_probosque: documentacion,
      declaratoria_sin_litigio: declaratoria,
      aviso_privacidad: aviso,
      nombre_predio: nombrePredio,
      localidad,
      programa_manejo: programaManejo,
      tiene_certificado: tieneCertificado,
      tipo_certificado: tieneCertificado ? tipoCertificado : '',
      datos_tecnicos: { ...datosTecnicos, carta_poder_activa: representacion ? 'si' : 'no' },
      refrendos: tieneRefrendo && folioRefrendo.trim() ? [{ anio: 2025, folio: folioRefrendo.trim() }] : [],
      personas: personas
        .filter((persona) => papelesActivos(tipo).has(persona.papel) || (representacion && CARTA.some((item) => item.papel === persona.papel)))
        .filter((persona) => [persona.nombre, persona.primer_apellido, persona.segundo_apellido, persona.cargo || ''].some((valor) => valor.trim()))
        .map((persona) => ({
          ...persona,
          nombre: persona.nombre.trim() || persona.primer_apellido.trim() || (persona.cargo || '').trim(),
          fecha_nacimiento: persona.fecha_nacimiento || null,
        })),
    };
    let guardada = solicitud;
    try {
      const ruta = solicitud ? `/solicitudes/${solicitud.id}` : '/solicitudes';
      let actual = await apiTramite<Solicitud>(ruta, { method: solicitud ? 'PATCH' : 'POST', body: JSON.stringify(cuerpo) });
      guardada = actual;
      const permitidos = new Set(documentos.map((item) => item.clave));
      const porEnviar = requisitos.length
        ? Object.fromEntries(Object.entries(archivos).filter(([clave]) => permitidos.has(clave)))
        : archivos;
      actual = await subirArchivos(actual, porEnviar);
      guardada = actual;
      const piezas = [partes.shp, partes.shx, partes.dbf].filter(Boolean).length;
      if (piezas === 3 && partes.shp && partes.shx && partes.dbf) {
        const predio = new FormData();
        predio.set('shp', partes.shp);
        predio.set('shx', partes.shx);
        predio.set('dbf', partes.dbf);
        actual = await apiTramite<Solicitud>(`/solicitudes/${actual.id}/shapefile`, { method: 'POST', body: predio });
      } else if (piezas > 0) {
        if (enviar) throw new Error('El shapefile va en tres archivos: .shp, .shx y .dbf');
        sessionStorage.setItem('fepi_solicitud_aviso', 'El borrador quedó guardado. Está en Expediente. El shapefile se guarda cuando estén .shp, .shx y .dbf.');
      } else if (vertices.length >= 3) {
        actual = await apiTramite<Solicitud>(`/solicitudes/${actual.id}/poligono`, {
          method: 'POST',
          body: JSON.stringify({ vertices }),
        });
      }
      if (enviar) {
        actual = await apiTramite<Solicitud>(`/solicitudes/${actual.id}/enviar`, { method: 'POST' });
      } else if (!sessionStorage.getItem('fepi_solicitud_aviso')) {
        sessionStorage.setItem('fepi_solicitud_aviso', 'El borrador quedó guardado. Está en Expediente.');
      }
      window.location.assign(`/tramite/solicitudes/${actual.id}`);
    } catch (causa) {
      const mensaje = mensajeDe(causa);
      if (guardada?.id && guardada.id !== solicitud?.id) {
        sessionStorage.setItem('fepi_solicitud_aviso', mensaje);
        window.location.assign(`/tramite/solicitudes/${guardada.id}`);
        return;
      }
      setError(mensaje);
    } finally {
      setOcupado(false);
    }
  }

  const hectareasPredio = hectareasDe(vertices) ?? (solicitud?.tiene_poligono && solicitud.superficie_ha != null ? Number(solicitud.superficie_ha) : null);

  function avisoDelPaso(indice: number) {
    if (indice === 0) return 'Falta el folio de refrendo o mantenimiento.';
    if (indice === 1) return 'Faltan el nombre, el primer apellido o el grupo de quien solicita.';
    if (indice === 2) return 'Faltan el nombre del predio, el municipio, la localidad o el polígono.';
    if (indice === 3 && programa === 'CC' && !tiposIgualesAlTotal(datosTecnicos)) return 'La suma de maderable, navideña y reforestación tiene que ser igual a la superficie total del predio.';
    if (indice === 3 && programa === 'PSA' && (datosTecnicos.anio_convenio || '').trim() && !anioConvenioValido(datosTecnicos.anio_convenio)) return 'El año del convenio se escribe con cuatro dígitos.';
    if (indice === 3 && programa === 'PSA' && !superficiesPsaDentro(datosTecnicos, hectareasPredio)) return hectareasPredio != null ? `La superficie estatal y la del convenio tienen que caber en el polígono del predio, de ${textoHectareas(hectareasPredio)} ha.` : 'Falta el polígono del predio para comparar las superficies.';
    if (indice === 3 && programa === 'RHF' && mensajeConceptosRestauracion(datosTecnicos)) return mensajeConceptosRestauracion(datosTecnicos);
    if (indice === 3) return 'Faltan datos técnicos de la solicitud.';
    if (indice === 4) {
      const filas = personasDelRegistro(tipo, personas);
      if (filas.some((persona) => mensajeEdad(persona.fecha_nacimiento))) return MENSAJE_MENOR_DE_EDAD;
      if (filas.some((persona) => mensajeCodigoPostal(persona.codigo_postal, consultasPostales[persona.papel]))) return MENSAJE_CODIGO_INEXISTENTE;
      if (filas.some((persona) => consultasPostales[persona.papel]?.codigo === persona.codigo_postal.trim() && consultasPostales[persona.papel]?.estado === 'pendiente')) return 'Se está consultando el código postal.';
      return 'Faltan datos del FO-PB-502. Cada persona lleva fecha de nacimiento, sexo, CURP de 18 caracteres, identificación y domicilio.';
    }
    if (indice === 5) return 'Faltan documentos de la solicitud.';
    return 'Faltan la declaratoria o el aviso de privacidad.';
  }

  function pasoIncompleto(indice: number) {
    return !pasoCompleto(indice) || (indice === 3 && programa === 'CC' && !tiposIgualesAlTotal(datosTecnicos));
  }

  function frenar(indice: number) {
    if (!pasoIncompleto(indice)) return false;
    setMarcarFaltantes(true);
    setError(avisoDelPaso(indice));
    window.setTimeout(() => document.querySelector('.campo-falta')?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 40);
    return true;
  }

  function pasoCompleto(indice: number): boolean {
    if (indice === 0) return !tieneRefrendo || Boolean(folioRefrendo.trim());
    if (indice === 1) {
      if (grupos.length === 0) return false;
      if (papelesActivos(tipo).has('denominacion') && !denominacion.nombre.trim()) return false;
      return FILAS_PERSONA.filter((fila) => fila.papel !== 'segunda' && papelesActivos(tipo).has(fila.papel)).every((fila) => {
        const persona = personas.find((item) => item.papel === fila.papel);
        return Boolean(persona?.nombre.trim() && persona.primer_apellido.trim());
      });
    }
    if (indice === 2) {
      const poligono = vertices.length >= 3 || Boolean(solicitud?.tiene_poligono) || Boolean(partes.shp && partes.shx && partes.dbf);
      if (!nombrePredio.trim() || !municipio || !localidad.trim() || !poligono) return false;
      return !tieneCertificado || Boolean(tipoCertificado.trim());
    }
    if (indice === 3) {
      if (programa === 'RHF' && mensajeConceptosRestauracion(datosTecnicos)) return false;
      const completos = (SECCIONES_TECNICAS[programa] || []).every((seccion) => seccion.lineas.every((linea) => {
        if (linea.marca) return linea.detalle && datosTecnicos[linea.clave] === 'si' ? Boolean((datosTecnicos[linea.detalle.clave] || '').trim()) : true;
        return Boolean((datosTecnicos[linea.clave] || '').trim());
      }));
      if (!completos) return false;
      if (programa === 'CC' && !tiposIgualesAlTotal(datosTecnicos)) return false;
      if (programa === 'PSA' && !anioConvenioValido(datosTecnicos.anio_convenio)) return false;
      if (programa === 'PSA' && !superficiesPsaDentro(datosTecnicos, hectareasPredio)) return false;
      return true;
    }
    if (indice === 4) {
      const filas = personasDelRegistro(tipo, personas);
      return filas.length > 0 && filas.every((persona) => registroCompleto(persona) && codigoPostalPermiteAvanzar(persona.codigo_postal, consultasPostales[persona.papel]));
    }
    if (indice === 5) return documentos.filter((item) => item.requerido).every((item) => Boolean(archivos[item.clave] || item.cargado));
    if (indice === 6) return declaratoria && aviso;
    return [0, 1, 2, 3, 4, 5, 6].every((anterior) => pasoCompleto(anterior));
  }

  const titular = personas.find((fila) => fila.papel === 'titular') || personaVacia('titular');
  const denominacion = personas.find((fila) => fila.papel === 'denominacion') || personaVacia('denominacion');
  const ponerArchivo = (clave: string, archivo: File | null) => setArchivos((mapa) => ({ ...mapa, [clave]: archivo }));
  const documentos = requisitos.map((item) => ({ clave: item.clave, titulo: item.nombre,
    texto: `${item.pendiente_normativo ? 'Documento del programa' : item.condicion} · ${item.obligatorio ? 'Obligatorio' : 'Opcional'}`,
    requerido: item.obligatorio, cargado: item.cargado, archivo_nombre: item.archivo_nombre }));
  const titulosPaso = [
    ['Refrendos', 'En esta pantalla se indica si ya hay un folio de refrendo o mantenimiento.'],
    ['Datos generales de la persona solicitante', 'En esta pantalla se registran los datos generales de quien solicita.'],
    ['Datos generales del predio', 'En esta pantalla se registran el predio y su ubicación.'],
    ['Datos técnicos del programa', 'En esta pantalla se presentan los datos técnicos del programa.'],
    ['FO-PB-502', 'En esta pantalla se registra a cada persona del FO-PB-502.'],
    ['Documentación', 'En esta pantalla se presentan los documentos que pide la convocatoria.'],
    ['Declaraciones', 'En esta pantalla se aceptan la declaratoria y el aviso de privacidad.'],
    ['Revisión', 'En esta pantalla se revisa la solicitud antes de enviarla. Al enviarla recibe un prefolio y un acuse en PDF con la fecha y la hora. El folio lo asigna después la delegación.'],
  ];

  if (!programa) {
    return (
      <div>
        <div className="page-heading">
          <IconoDocumento />
          <div>
            <h1>Solicitud de apoyo forestal</h1>
            <p className="subtitle">Esta convocatoria tiene varios programas. Eliges uno y el formulario ya no vuelve a preguntarlo.</p>
          </div>
        </div>
        <div className="acciones">
          {convocatoria.programas.map((item) => (
            <Link key={item.clave} className={accion} to={`/tramite/solicitudes/nueva?convocatoria=${convocatoria.id}&programa=${item.clave}`}>{item.nombre}</Link>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="page-heading">
        <IconoDocumento />
        <div>
          <h1>{editable ? `Solicitud de apoyo forestal - ${PROGRAMAS[programa] || programa}` : (nombrePredio || 'Solicitud')}</h1>
          <p className="subtitle">
            {editable
              ? 'Llenas los datos del programa de esta convocatoria y la envías a la delegación.'
                : cuenta?.puesto === 'delegacion'
                ? `${PROGRAMAS[programa] || programa} · ${municipio || 'Sin municipio'}. Revisas lo enviado, guardas el comprobante o pides una corrección.`
                : cuenta?.puesto === 'unidad_juridica'
                  ? 'En esta pantalla se revisan la Solicitud Única, el registro de la persona y la documentación legal de la solicitud.'
                  : cuenta?.puesto === 'area_tecnica'
                    ? (programa === 'MFS' ? 'En esta pantalla se revisan el polígono del estudio, la superficie arbolada, el área natural protegida y la sobreposición.' : 'En esta pantalla se revisan el polígono propuesto y el de la visita, la superficie comprobada, los datos del terreno, el diagnóstico y la minuta de la delegación.')
                    : `${PROGRAMAS[programa] || programa} · ${municipio || 'Sin municipio'}. Ya se envió y aquí solo se consulta.`}
          </p>
        </div>
      </div>
      {editable ? (
        <div>
          {enCorreccion ? (
            <section className="bloque" style={{ marginBottom: 16 }}>
              <h2>Qué hay que corregir</h2>
              <DetalleCorreccion correccion={solicitud?.correccion} revision={solicitud?.revision_delegacion} fecha={solicitud?.fecha_limite_subsanacion} />
            </section>
          ) : null}
          <nav className="steps" aria-label="Progreso de la solicitud" style={{ ['--avance' as string]: paso }}>
            {PASOS.map((nombre, indice) => {
              const completo = indice < paso && pasoCompleto(indice);
              const clase = indice === paso ? 'step active' : indice < paso ? (completo ? 'step complete' : 'step partial') : 'step';
              return (
              <button key={nombre} type="button" className={clase} onClick={() => {
                if (indice > paso && frenar(paso)) return;
                setError('');
                setPaso(indice);
              }}>
                <div className="step-circle">{indice < paso ? <Marca listo /> : indice + 1}</div>
                <span>{nombre}</span>
              </button>
              );
            })}
          </nav>
          <section className="form-card">
            <div className="form-inner">
              <div className="form-title">
                <span className="number">{paso + 1}</span>
                <div><h2>{titulosPaso[paso][0]}</h2><p>{titulosPaso[paso][1]}</p></div>
              </div>
              {paso === 0 ? (
                <div>
                  <p className="helper">{convocatoria.titulo}. {PROGRAMAS[programa] || programa}.</p>
                  <p className="field-label">¿Hay folio de refrendo o mantenimiento?</p>
                  <div className="radio-row">
                    <label><input type="radio" name="refrendo" checked={tieneRefrendo} onChange={() => setTieneRefrendo(true)} /> Sí</label>
                    <label><input type="radio" name="refrendo" checked={!tieneRefrendo} onChange={() => setTieneRefrendo(false)} /> No</label>
                  </div>
                  {tieneRefrendo ? (
                    <div className="field-group" style={{ marginTop: 14 }}>
                      <Texto etiqueta="Folios de refrendo / mantenimiento (2023, 2024, 2025)" valor={folioRefrendo} placeholder="" requerido falta={marcarFaltantes && !folioRefrendo.trim()} onChange={setFolioRefrendo} />
                    </div>
                  ) : null}
                </div>
              ) : null}
              {paso === 1 ? (
                <div>
                  <div className="field-label">Tipo de persona solicitante</div>
                  <div className="applicant-types" role="radiogroup">
                    {ETIQUETAS.map((item) => (
                      <label key={item.id} className="applicant-type">
                        <input type="radio" name="etiqueta" checked={etiqueta === item.id} onChange={() => {
                          setEtiqueta(item.id);
                          setTipo(item.tipo);
                          if (item.tipo === 'nucleo_agrario') setRepresentacion(false);
                          const activos = papelesActivos(item.tipo);
                          setPersonas((lista) => lista.map((persona) => (activos.has(persona.papel) ? persona : personaVacia(persona.papel))));
                        }} />
                        <span className="applicant-text"><strong>{item.nombre}</strong></span>
                      </label>
                    ))}
                  </div>
                  <div className="field-group" style={{ marginTop: 14 }}>
                    <Texto etiqueta="Denominación o razón social" valor={denominacion.nombre} placeholder="" requerido bloqueado={!papelesActivos(tipo).has('denominacion')} falta={marcarFaltantes && papelesActivos(tipo).has('denominacion') && !denominacion.nombre.trim()} onChange={(valor) => actualizar('denominacion', { ...denominacion, nombre: valor })} />
                  </div>
                  <div className="tabla-persona">
                    <div className="persona-encabezado">
                      <span>Cargo</span>
                      <span>Nombre(s)</span>
                      <span>Primer apellido</span>
                      <span>Segundo apellido</span>
                    </div>
                    {FILAS_PERSONA.map((fila) => {
                      const persona = personas.find((item) => item.papel === fila.papel) || personaVacia(fila.papel);
                      const activo = papelesActivos(tipo).has(fila.papel);
                      const obligatoria = activo && fila.papel !== 'segunda';
                      return (
                        <div key={fila.papel} className={activo ? 'persona-fila' : 'persona-fila bloqueada'}>
                          <p>{tipo === 'persona_juridica' && fila.papel === 'titular' ? 'Representante legal' : fila.etiqueta}</p>
                          <input className={marcarFaltantes && obligatoria && !persona.nombre.trim() ? 'campo-falta' : undefined} aria-label={`Nombre de ${fila.etiqueta}`} placeholder="Nombre(s)" value={activo ? persona.nombre : ''} disabled={!activo} onChange={(evento) => actualizar(fila.papel, { ...persona, nombre: evento.target.value })} />
                          <input className={marcarFaltantes && obligatoria && !persona.primer_apellido.trim() ? 'campo-falta' : undefined} aria-label={`Primer apellido de ${fila.etiqueta}`} placeholder="Primer apellido" value={activo ? persona.primer_apellido : ''} disabled={!activo} onChange={(evento) => actualizar(fila.papel, { ...persona, primer_apellido: evento.target.value })} />
                          <input aria-label={`Segundo apellido de ${fila.etiqueta}`} placeholder="Segundo apellido" value={activo ? persona.segundo_apellido : ''} disabled={!activo} onChange={(evento) => actualizar(fila.papel, { ...persona, segundo_apellido: evento.target.value })} />
                        </div>
                      );
                    })}
                  </div>
                  {tipo !== 'nucleo_agrario' ? <div>
                    <label><input type="checkbox" checked={representacion} onChange={(evento) => setRepresentacion(evento.target.checked)} /> Utilizar carta poder</label>
                    {representacion ? CARTA.map((item) => {
                      const persona = personas.find((p) => p.papel === item.papel) || personaVacia(item.papel);
                      return <div className="field-row" key={item.papel}>
                        <Texto etiqueta={item.etiqueta} valor={persona.nombre} placeholder="Nombre completo" onChange={(valor) => actualizar(item.papel, { ...persona, nombre: valor })} />
                        <Texto etiqueta={`CURP de ${item.etiqueta} (si está disponible)`} valor={persona.curp} placeholder="" onChange={(valor) => actualizar(item.papel, { ...persona, curp: valor.toUpperCase().slice(0, 18) })} />
                      </div>;
                    }) : null}
                  </div> : null}
                  <div className={marcarFaltantes && grupos.length === 0 ? 'field-label campo-falta' : 'field-label'} style={{ marginTop: 18 }}>¿La persona solicitante forma parte de uno de estos grupos?</div>
                  <div className="quality-options">
                    {GRUPOS.map((item) => (
                      <label key={item.id} className="quality-option">
                        <input type="checkbox" checked={grupos.includes(item.id)} onChange={() => alternarGrupo(item.id)} />
                        {item.nombre}
                      </label>
                    ))}
                  </div>
                </div>
              ) : null}
              {paso === 2 ? (
                <div>
                  <div className="part-heading"><strong>Identificación del predio</strong></div>
                  <div className="field-group">
                    <Texto etiqueta="Nombre del predio" valor={nombrePredio} placeholder="Ej. El Encinal" requerido falta={marcarFaltantes && !nombrePredio.trim()} onChange={setNombrePredio} />
                  </div>
                  <div className="field-row" style={{ marginTop: 14 }}>
                    <div className="field-group">
                      <label className={marcarFaltantes && !municipio ? 'field-label campo-falta' : 'field-label'}>Municipio <span className="required">*</span></label>
                      <select className={marcarFaltantes && !municipio ? 'campo-falta' : undefined} value={municipio} onChange={(evento) => {
                        const nombre = evento.target.value;
                        setMunicipio(nombre);
                        const oficina = delegacionDe(nombre);
                        if (oficina) setDelegacion(oficina);
                      }}>
                        <option value="">Municipio</option>
                        {municipio && !delegacionDe(municipio) ? <option value={municipio}>{municipio}</option> : null}
                        {MUNICIPIOS.map((grupo) => (
                          <optgroup key={grupo.delegacion} label={grupo.delegacion}>
                            {[...grupo.nombres].sort((a, b) => a.localeCompare(b, 'es')).map((nombre) => <option key={nombre} value={nombre}>{nombre}</option>)}
                          </optgroup>
                        ))}
                      </select>
                    </div>
                    <div className="field-group"><Texto etiqueta="Población o localidad" valor={localidad} placeholder="Ej. San Pedro" requerido falta={marcarFaltantes && !localidad.trim()} onChange={setLocalidad} /></div>
                  </div>
                  <div className="part-heading"><strong>Polígono del predio</strong></div>
                  <p className="field-helper">Va en los cinco programas. La superficie sale del contorno. Márcalo en el mapa o sube el shapefile completo. El contorno claro es el municipio elegido.</p>
                  <MapaPoligono className={marcarFaltantes && vertices.length < 3 && !solicitud?.tiene_poligono && !(partes.shp && partes.shx && partes.dbf) ? 'mapa campo-falta' : 'mapa'} vertices={vertices} municipio={municipio} onChange={setVertices} />
                  <div className="mapa-acciones">
                    <button type="button" className="btn btn-outline" onClick={() => setVertices((lista) => lista.slice(0, -1))}>Quitar último punto</button>
                    <BotonShapefile partes={partes} onPartes={setPartes} onVertices={setVertices} onError={setError} />
                  </div>
                  {solicitud?.tiene_poligono ? <p className="field-helper">Polígono guardado. Superficie: {solicitud.superficie_ha} ha.</p> : null}
                  <div className="part-heading"><strong>Programa de Manejo Forestal y certificado</strong></div>
                  <p className="field-label">Predio con PMF vigente</p>
                  <div className="radio-row">
                    <label><input type="radio" name="pmf" checked={programaManejo} onChange={() => setProgramaManejo(true)} /> Sí</label>
                    <label><input type="radio" name="pmf" checked={!programaManejo} onChange={() => setProgramaManejo(false)} /> No</label>
                  </div>
                  <p className="field-label" style={{ marginTop: 14 }}>Certificado</p>
                  <div className="radio-row">
                    <label><input type="radio" name="certificado" checked={tieneCertificado} onChange={() => setTieneCertificado(true)} /> Sí</label>
                    <label><input type="radio" name="certificado" checked={!tieneCertificado} onChange={() => setTieneCertificado(false)} /> No</label>
                  </div>
                  {tieneCertificado ? (
                    <div className="field-group" style={{ marginTop: 14 }}>
                      <Texto etiqueta="Tipo" valor={tipoCertificado} placeholder="" requerido falta={marcarFaltantes && !tipoCertificado.trim()} onChange={setTipoCertificado} />
                    </div>
                  ) : null}
                </div>
              ) : null}
              {paso === 3 ? (
                <div>
                  <DatosTecnicos programa={programa} valores={datosTecnicos} marcar={marcarFaltantes} hectareasPredio={hectareasPredio} onChange={setDatosTecnicos} notaTotal={hectareasDe(vertices) != null ? `Sale del polígono: ${textoHectareas(hectareasDe(vertices) || 0)} ha. El dato se puede corregir si el cálculo queda corto o se pasa.` : undefined} />
                  {programa === 'RHF' && mensajeConceptosRestauracion(datosTecnicos) ? (
                    <p className="aviso">{mensajeConceptosRestauracion(datosTecnicos)}</p>
                  ) : null}
                  {programa === 'CC' && datosTecnicos.superficie_total?.trim() && TIPOS_CARBONO.some((clave) => (datosTecnicos[clave] || '').trim()) ? (
                    <p className={tiposIgualesAlTotal(datosTecnicos) ? 'field-helper' : 'aviso'}>
                      {tiposIgualesAlTotal(datosTecnicos)
                        ? `Maderable, navideña y reforestación suman ${textoHectareas(sumaTiposCarbono(datosTecnicos))} ha, igual que la superficie total.`
                        : `Maderable, navideña y reforestación suman ${textoHectareas(Math.round(sumaTiposCarbono(datosTecnicos) * 10000) / 10000)} ha. Tienen que sumar la superficie total del predio, ${datosTecnicos.superficie_total.trim()} ha.`}
                    </p>
                  ) : null}
                </div>
              ) : null}
              {paso === 4 ? (
                <Registro502 personas={personasDelRegistro(tipo, personas)} marcar={marcarFaltantes} onChange={actualizar} colonias={colonias} consultas={consultasPostales} onCodigoPostal={completarCodigoPostal} />
              ) : null}
              {paso === 5 ? (
                <div>
                  <p className="field-label">¿La documentación ya obra en PROBOSQUE y no pasa de tres años?</p>
                  <div className="radio-row">
                    <label><input type="radio" name="documentacion" checked={documentacion} onChange={() => setDocumentacion(true)} /> Sí</label>
                    <label><input type="radio" name="documentacion" checked={!documentacion} onChange={() => setDocumentacion(false)} /> No</label>
                  </div>
                  {documentacion ? <p className="helper">La documentación previa queda sujeta a comprobación de vigencia y aplicabilidad.</p> : null}
                  {errorRequisitos ? <p className="aviso">No se pudieron consultar los requisitos: {errorRequisitos}</p> : null}
                  {documentos.map((item) => (
                    <FilaDoc key={item.clave} titulo={item.titulo} texto={item.texto} clave={item.clave} archivos={archivos} guardado={item.archivo_nombre || undefined} onArchivo={ponerArchivo} requerido={item.requerido} falta={marcarFaltantes && item.requerido && !item.cargado && !archivos[item.clave]} />
                  ))}
                  {documentacion ? null : <p className="docs-footnote">Los documentos de ejido, comunidad o persona jurídica aparecen según el tipo de solicitante. El documento del programa aparece según el programa de la solicitud.</p>}
                </div>
              ) : null}
              {paso === 6 ? (
                <div className="declaration-list">
                  <label className={marcarFaltantes && !declaratoria ? 'declaration-line campo-falta' : 'declaration-line'}>
                    <input type="checkbox" checked={declaratoria} onChange={(evento) => setDeclaratoria(evento.target.checked)} />
                    <span><strong>No litigio ni gravámenes.</strong> Manifiesto que el predio no presenta problemas de litigio ni condicionantes.</span>
                  </label>
                  <label className={marcarFaltantes && !aviso ? 'declaration-line campo-falta' : 'declaration-line'}>
                    <input type="checkbox" checked={aviso} onChange={(evento) => setAviso(evento.target.checked)} />
                    <span><strong>Aviso de privacidad.</strong> Acepto el aviso y los derechos ARCO. El correo se guarda y los avisos se leen aquí.</span>
                  </label>
                </div>
              ) : null}
              {paso === 7 ? (
                <div className="review-grid">
                  <article className="review-card">
                    <div className="review-header"><h3>Refrendos</h3><button type="button" className="btn btn-outline" onClick={() => setPaso(0)}>Editar</button></div>
                    <div className="review-body"><dl>
                      <div className="review-row"><dt>Programa</dt><dd>{PROGRAMAS[programa] || programa}</dd></div>
                      <div className="review-row"><dt>Convocatoria</dt><dd>{convocatoria.titulo}</dd></div>
                      <div className="review-row"><dt>Folio de refrendo</dt><dd>{tieneRefrendo ? (folioRefrendo || '—') : 'No'}</dd></div>
                    </dl></div>
                  </article>
                  <article className="review-card">
                    <div className="review-header"><h3>Datos del solicitante</h3><button type="button" className="btn btn-outline" onClick={() => setPaso(1)}>Editar</button></div>
                    <div className="review-body"><dl>
                      <div className="review-row"><dt>Tipo</dt><dd>{ETIQUETAS.find((item) => item.id === etiqueta)?.nombre || etiqueta}</dd></div>
                      <div className="review-row"><dt>Denominación</dt><dd>{denominacion.nombre || '—'}</dd></div>
                      <div className="review-row"><dt>Solicitante</dt><dd>{[titular.nombre, titular.primer_apellido, titular.segundo_apellido].filter(Boolean).join(' ') || '—'}</dd></div>
                      <div className="review-row"><dt>Grupos</dt><dd>{grupos.map((id) => GRUPOS.find((item) => item.id === id)?.nombre || id).join(', ') || '—'}</dd></div>
                    </dl></div>
                  </article>
                  <article className="review-card">
                    <div className="review-header"><h3>Predio</h3><button type="button" className="btn btn-outline" onClick={() => setPaso(2)}>Editar</button></div>
                    <div className="review-body"><dl>
                      <div className="review-row"><dt>Nombre</dt><dd>{nombrePredio || '—'}</dd></div>
                      <div className="review-row"><dt>Municipio</dt><dd>{municipio || '—'}</dd></div>
                      <div className="review-row"><dt>PMF vigente</dt><dd>{programaManejo ? 'Sí' : 'No'}</dd></div>
                      <div className="review-row"><dt>Certificado</dt><dd>{tieneCertificado ? (tipoCertificado || 'Sí') : 'No'}</dd></div>
                    </dl></div>
                  </article>
                  <article className="review-card">
                    <div className="review-header"><h3>Datos técnicos</h3><button type="button" className="btn btn-outline" onClick={() => setPaso(3)}>Editar</button></div>
                    <div className="review-body"><dl>
                      {lineasTecnicas(programa, datosTecnicos).map((fila) => (
                        <div key={fila.clave} className="review-row larga"><dt>{fila.etiqueta}</dt><dd>{fila.valor}</dd></div>
                      ))}
                      {lineasTecnicas(programa, datosTecnicos).length === 0 ? <p className="helper">Sin datos técnicos.</p> : null}
                    </dl></div>
                  </article>
                  <article className="review-card">
                    <div className="review-header"><h3>FO-PB-502</h3><button type="button" className="btn btn-outline" onClick={() => setPaso(4)}>Editar</button></div>
                    <div className="review-body"><dl>
                      {personasDelRegistro(tipo, personas).map((persona) => (
                        <div key={persona.papel} className="review-row larga">
                          <dt>{FILAS_PERSONA.find((fila) => fila.papel === persona.papel)?.etiqueta || persona.papel}</dt>
                          <dd>{[persona.curp, persona.municipio_domicilio].filter(Boolean).join(' · ') || '—'}</dd>
                        </div>
                      ))}
                    </dl></div>
                  </article>
                  <article className="review-card">
                    <div className="review-header"><h3>Declaraciones</h3><button type="button" className="btn btn-outline" onClick={() => setPaso(6)}>Editar</button></div>
                    <div className="review-body"><dl>
                      <div className="review-row"><dt>Declaratoria</dt><dd>{declaratoria ? 'Aceptada' : 'Falta'}</dd></div>
                      <div className="review-row"><dt>Aviso</dt><dd>{aviso ? 'Aceptado' : 'Falta'}</dd></div>
                    </dl></div>
                  </article>
                </div>
              ) : null}
            </div>
            {error ? <p className={error.startsWith('El borrador quedó guardado') ? 'nota' : 'aviso'}>{error}</p> : null}
            <div className="footer">
              <div className="footer-left">
                <button type="button" className="btn btn-outline" disabled={paso === 0} onClick={() => setPaso(paso - 1)}>Anterior</button>
                <button type="button" className="btn btn-outline" disabled={ocupado} onClick={() => guardar(false)}>Guardar borrador</button>
              </div>
              {paso < 7 ? (
                <button type="button" className="btn btn-primary" onClick={() => {
                  if (frenar(paso)) return;
                  setError('');
                  setPaso(paso + 1);
                }}>Siguiente</button>
              ) : (
                <button type="button" className="btn btn-primary" disabled={ocupado} onClick={() => {
                  const primero = [0, 1, 2, 3, 4, 5, 6].find((indice) => pasoIncompleto(indice));
                  if (primero != null) {
                    setPaso(primero);
                    setMarcarFaltantes(true);
                    setError(avisoDelPaso(primero));
                    window.setTimeout(() => document.querySelector('.campo-falta')?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 80);
                    return;
                  }
                  if (errorRequisitos || !requisitos.length) { setError('No fue posible verificar los requisitos documentales.'); setPaso(5); return; }
                  guardar(true);
                }}>Enviar</button>
              )}
            </div>
          </section>
        </div>
      ) : (
        <>
          {solicitud ? <Lectura solicitud={solicitud} convocatoria={convocatoria} marcas={revisar ? marcas : undefined} onMarca={revisar ? ponerMarca : undefined} onNota={revisar ? ponerNota : undefined} onCambio={onCambio} alcance={cuenta?.puesto === 'unidad_juridica' ? 'juridico' : cuenta?.puesto === 'area_tecnica' ? 'tecnico' : undefined} /> : null}
          {revisar ? <button type="button" className="btn btn-outline" onClick={guardarRevision}>Guardar borrador de revisión</button> : null}
          {revisar && error ? <p className="aviso">{error}</p> : null}
          {solicitud && cuenta?.puesto === 'delegacion' ? <ComprobanteRecepcion solicitud={solicitud} marcas={marcas} fechaCierre={convocatoria.vigencia_fin} onCambio={onCambio} /> : null}
          {solicitud && cuenta?.puesto === 'unidad_juridica' ? <DictamenJuridico solicitud={solicitud} marcas={marcas} onCambio={onCambio} /> : null}
          {solicitud && cuenta?.puesto === 'area_tecnica' && solicitud.estado !== 'recibida' ? <DictamenTecnico solicitud={solicitud} onCambio={onCambio} /> : null}
          {cuenta?.puesto === 'unidad_juridica' || cuenta?.puesto === 'area_tecnica' ? null : <p className="nota" style={{ marginTop: 16 }}>
            {solicitud?.estado === 'recibida'
              ? cuenta?.puesto === 'delegacion'
                ? `Folio ${solicitud.folio}. Los documentos aceptados permanecen aceptados. La corrección de la visita se activa en la validación de superficie.`
                : `Folio ${solicitud.folio}. La solicitud ya solo se consulta. El dictamen jurídico es otro paso y otro puesto.`
              : solicitud?.estado === 'subsanacion'
                ? 'La solicitud volvió a quien la envió. El texto de cada corrección y la fecha límite están en su expediente y en sus avisos.'
                : cuenta?.puesto === 'delegacion'
                  ? 'Guardar comprobante asigna el folio. Pedir corrección devuelve la solicitud. La fecha límite es el cierre de la convocatoria.'
                  : solicitud?.estado === 'enviada'
                    ? `Prefolio ${solicitud.prefolio || '—'}. La solicitud ya fue enviada. La delegación todavía no le asigna folio.`
                    : convocatoria.lectura !== 'Recepción abierta'
                      ? 'La recepción no está abierta, así que no se puede aplicar.'
                      : 'Esta solicitud solo se consulta.'}
          </p>}
        </>
      )}
    </div>
  );
}

function personasIniciales(solicitud: Solicitud | null) {
  return ['denominacion', ...FILAS_PERSONA.map((item) => item.papel), ...CARTA.map((item) => item.papel)].map((papel) => {
    const previa = solicitud?.personas.find((persona) => persona.papel === papel)
      || (papel === 'titular' ? solicitud?.personas.find((persona) => persona.papel === 'presidencia') : undefined);
    return previa ? { ...personaVacia(papel), ...previa, papel, fecha_nacimiento: previa.fecha_nacimiento || '' } : personaVacia(papel);
  });
}

function Registro502({ personas, marcar, onChange, colonias, consultas, onCodigoPostal }: { personas: Persona[]; marcar?: boolean; onChange: (papel: string, persona: Persona) => void; colonias: Record<string, string[]>; consultas: Record<string, ConsultaPostal>; onCodigoPostal: (papel: string, persona: Persona) => void }) {
  if (personas.length === 0) return <p className="helper">Primero se captura el nombre en Solicitante.</p>;
  return (
    <div>
      <p className="field-helper">Nombre y apellidos salen de Solicitante. Municipio, localidad y entidad salen del predio. El dato se corrige si no coincide.</p>
      {personas.map((persona) => {
        const cambiar = (campo: keyof Persona, valor: string) => onChange(persona.papel, { ...persona, [campo]: valor });
        const vacio = (valor: string) => Boolean(marcar && !valor.trim());
        const avisoEdad = mensajeEdad(persona.fecha_nacimiento);
        const avisoCodigo = mensajeCodigoPostal(persona.codigo_postal, consultas[persona.papel]);
        return (
          <Fragment key={persona.papel}>
            <div className="part-heading"><strong>{FILAS_PERSONA.find((fila) => fila.papel === persona.papel)?.etiqueta || persona.papel}</strong></div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Nombre(s)" valor={persona.nombre} placeholder="" requerido falta={vacio(persona.nombre)} onChange={(valor) => cambiar('nombre', valor)} /></div>
              <div className="field-group"><Texto etiqueta="Primer apellido" valor={persona.primer_apellido} placeholder="" requerido falta={vacio(persona.primer_apellido)} onChange={(valor) => cambiar('primer_apellido', valor)} /></div>
            </div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Segundo apellido" valor={persona.segundo_apellido} placeholder="" onChange={(valor) => cambiar('segundo_apellido', valor)} /></div>
              <div className="field-group">
                <Texto etiqueta="Fecha de nacimiento" valor={persona.fecha_nacimiento} placeholder="" tipo="date" requerido falta={vacio(persona.fecha_nacimiento) || Boolean(avisoEdad)} onChange={(valor) => cambiar('fecha_nacimiento', valor)} />
                {avisoEdad ? <p className="aviso">{avisoEdad}</p> : null}
              </div>
            </div>
            <div className="field-row">
              <div className={vacio(persona.sexo) ? 'field-group campo-falta' : 'field-group'}>
                <label>Sexo<span className="required"> *</span></label>
                <select value={persona.sexo} onChange={(evento) => cambiar('sexo', evento.target.value)}>
                  <option value="">Sexo</option>
                  <option value="Hombre">Hombre</option>
                  <option value="Mujer">Mujer</option>
                </select>
              </div>
              <div className="field-group">
                <label>Estado civil</label>
                <select value={persona.estado_civil} onChange={(evento) => cambiar('estado_civil', evento.target.value)}>
                  <option value="">Estado civil</option>
                  {ESTADOS_CIVILES.map((item) => <option key={item} value={item}>{item}</option>)}
                  {persona.estado_civil && !ESTADOS_CIVILES.includes(persona.estado_civil) ? <option value={persona.estado_civil}>{persona.estado_civil}</option> : null}
                </select>
              </div>
            </div>
            <div className="field-row">
              <div className="field-group">
                <label>Grado de estudios</label>
                <select value={persona.grado_estudios} onChange={(evento) => cambiar('grado_estudios', evento.target.value)}>
                  <option value="">Grado de estudios</option>
                  {GRADOS_ESTUDIO.map((item) => <option key={item} value={item}>{item}</option>)}
                  {persona.grado_estudios && !GRADOS_ESTUDIO.includes(persona.grado_estudios) ? <option value={persona.grado_estudios}>{persona.grado_estudios}</option> : null}
                </select>
              </div>
              <div className={vacio(persona.tipo_identificacion) ? 'field-group campo-falta' : 'field-group'}>
                <label>Tipo de identificación<span className="required"> *</span></label>
                <select value={persona.tipo_identificacion} onChange={(evento) => cambiar('tipo_identificacion', evento.target.value)}>
                  <option value="">Tipo</option>
                  {IDENTIFICACIONES.map((item) => <option key={item.id} value={item.id}>{item.nombre}</option>)}
                </select>
              </div>
            </div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Clave o folio de la identificación" valor={persona.folio_identificacion} placeholder="" requerido falta={vacio(persona.folio_identificacion)} onChange={(valor) => cambiar('folio_identificacion', valor)} /></div>
              <div className="field-group"><Texto etiqueta="Nacionalidad" valor={persona.nacionalidad} placeholder="" onChange={(valor) => cambiar('nacionalidad', valor)} /></div>
            </div>
            <label><input type="checkbox" checked={persona.sin_domicilio} onChange={(evento) => onChange(persona.papel, { ...persona, sin_domicilio: evento.target.checked })} /> La identificación no contiene domicilio</label>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Entidad de nacimiento" valor={persona.entidad_nacimiento} placeholder="" onChange={(valor) => cambiar('entidad_nacimiento', valor)} /></div>
              <div className="field-group">
                <Texto etiqueta="CURP" valor={persona.curp} placeholder="" requerido falta={Boolean(marcar && !/^[A-Z0-9]{18}$/i.test(persona.curp.trim()))} onChange={(valor) => cambiar('curp', valor.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 18))} />
                {persona.curp.trim() && !/^[A-Z0-9]{18}$/i.test(persona.curp.trim()) ? <p className="aviso">La CURP lleva 18 caracteres.</p> : null}
              </div>
            </div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Teléfono fijo" valor={persona.telefono_fijo} placeholder="" onChange={(valor) => cambiar('telefono_fijo', valor)} /></div>
              <div className="field-group"><Texto etiqueta="Celular" valor={persona.celular} placeholder="" onChange={(valor) => cambiar('celular', valor)} /></div>
            </div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Correo" valor={persona.correo} placeholder="" onChange={(valor) => cambiar('correo', valor)} /></div>
              <div className="field-group"><Texto etiqueta="Red social" valor={persona.red_social} placeholder="" onChange={(valor) => cambiar('red_social', valor)} /></div>
            </div>
            <div className="part-heading"><strong>Domicilio</strong></div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Calle" valor={persona.calle} placeholder="" requerido falta={vacio(persona.calle)} onChange={(valor) => cambiar('calle', valor)} /></div>
              <div className="field-group"><Texto etiqueta="Número exterior" valor={persona.numero_exterior} placeholder="" onChange={(valor) => cambiar('numero_exterior', valor)} /></div>
            </div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Número interior" valor={persona.numero_interior} placeholder="" onChange={(valor) => cambiar('numero_interior', valor)} /></div>
            </div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Entre calle" valor={persona.entre_calles} placeholder="" onChange={(valor) => cambiar('entre_calles', valor)} /></div>
              <div className="field-group"><Texto etiqueta="Y calle" valor={persona.y_calle || ''} placeholder="" onChange={(valor) => cambiar('y_calle', valor)} /></div>
            </div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Referencia" valor={persona.referencia_domicilio} placeholder="" onChange={(valor) => cambiar('referencia_domicilio', valor)} /></div>
              <div className="field-group">
                {colonias[persona.papel]?.length > 1 ? (
                  <>
                    <label>Colonia</label>
                    <select value={persona.colonia} onChange={(evento) => cambiar('colonia', evento.target.value)}>
                      <option value="">Colonia</option>
                      {colonias[persona.papel].map((nombre) => <option key={nombre} value={nombre}>{nombre}</option>)}
                    </select>
                  </>
                ) : <Texto etiqueta="Colonia" valor={persona.colonia} placeholder="" onChange={(valor) => cambiar('colonia', valor)} />}
              </div>
            </div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Localidad" valor={persona.localidad_domicilio} placeholder="" onChange={(valor) => cambiar('localidad_domicilio', valor)} /></div>
              <div className="field-group"><Texto etiqueta="Municipio" valor={persona.municipio_domicilio} placeholder="" requerido falta={vacio(persona.municipio_domicilio)} onChange={(valor) => cambiar('municipio_domicilio', valor)} /></div>
            </div>
            <div className="field-row">
              <div className="field-group"><Texto etiqueta="Entidad" valor={persona.entidad_domicilio} placeholder="" onChange={(valor) => cambiar('entidad_domicilio', valor)} /></div>
              <div className="field-group">
                <Texto etiqueta="Código postal" valor={persona.codigo_postal} placeholder="" requerido falta={Boolean(marcar && !/^\d{5}$/.test(persona.codigo_postal.trim())) || Boolean(avisoCodigo)} onChange={(valor) => {
                  const limpio = valor.replace(/\D/g, '').slice(0, 5);
                  cambiar('codigo_postal', limpio);
                  onCodigoPostal(persona.papel, { ...persona, codigo_postal: limpio });
                }} />
                {persona.codigo_postal.trim() && !/^\d{5}$/.test(persona.codigo_postal.trim()) ? <p className="aviso">El código postal lleva 5 dígitos.</p> : null}
                {avisoCodigo ? <p className="aviso">{avisoCodigo}</p> : null}
              </div>
            </div>
          </Fragment>
        );
      })}
    </div>
  );
}

function hectarea(valor?: string | null) {
  if (valor == null || valor.trim() === '') return null;
  const numero = Number(valor);
  return Number.isFinite(numero) ? numero : null;
}

const HECTAREAS_RHF: Record<string, string[]> = {
  modalidad_uno: ['modalidad_uno'],
  modalidad_dos: ['modalidad_dos'],
  bosques_agua: ['bosques_agua'],
  preservacion: ['preservacion_2023', 'preservacion_2024', 'preservacion_2025'],
};

function superficieFactibleRestauracion(datos: Record<string, string> | undefined, conceptos: Record<string, string>) {
  let miles = 0;
  for (const [clave, campos] of Object.entries(HECTAREAS_RHF)) {
    if (conceptos[clave] !== 'factible') continue;
    for (const campo of campos) {
      const texto = String(datos?.[campo] || '').trim().replace(',', '.');
      const numero = Number(texto);
      if (texto && Number.isFinite(numero) && numero > 0) miles += Math.round(numero * 10000);
    }
  }
  if (!miles) return '';
  return String(miles / 10000);
}

const CLAVES_PSA = ['cobertura', 'apoyo_anterior', 'otro_pago', 'tala', 'plagas', 'agua', 'grupo', 'anp', 'inecc', 'recarga', 'acuifero', 'certificado'] as const;
const NOMBRES_PSA: Record<string, string> = {
  cobertura: '1. Cobertura', apoyo_anterior: '2. Apoyos del año anterior', otro_pago: '3. Otro pago por servicios ambientales',
  tala: '4. Tala clandestina', plagas: '5. Plagas o enfermedades', agua: '6. Agua', grupo: '7. Persona indígena o mujer',
  anp: '8. Área natural protegida', inecc: '9. Riesgo de deforestación del INECC', recarga: '12. Áreas prioritarias de recarga',
  acuifero: '13. Acuífero', certificado: '14. Certificado de buen manejo',
};
const OPCIONES_PSA: Record<string, [string, string][]> = {
  cobertura: [['8', 'Bosque templado, 8. Mínimo 50 %'], ['5', 'Bosque tropical caducifolio, 5. Mínimo 40 %'], ['3', 'Vegetación semiárida, 3. Mínimo 40 %']],
  apoyo_anterior: [['5', 'No, 5'], ['3', 'Sí, 3']],
  otro_pago: [['5', '5'], ['3', '3']],
  tala: [['8', 'No, 8'], ['5', 'Sí, 5']],
  plagas: [['5', 'No, 5'], ['3', 'Sí, 3']],
  agua: [['10', 'Río o arroyo permanente, 10'], ['7', 'Cuerpo o corriente intermitente, 7'], ['5', 'Ninguno, 5']],
  grupo: [['5', 'Mujer o persona indígena, 5'], ['3', 'Otro caso, 3']],
  anp: [['10', '10'], ['7', '7'], ['5', '5']],
  inecc: [['10', '10'], ['7', '7'], ['5', '5']],
  recarga: [['10', 'En área prioritaria, 10'], ['5', 'Fuera, 5']],
  acuifero: [['10', 'Sobreexplotado o en déficit, 10'], ['5', 'Con disponibilidad, 5']],
  certificado: [['14', 'Sí, 14'], ['5', 'No, 5']],
};
const AYUDA_PSA: Record<string, string> = {
  cobertura: 'Si la cobertura medida queda debajo del mínimo de su formación, la marca solo puede ser No factible.',
  apoyo_anterior: '5 si no hubo apoyo el año anterior. 3 si sí lo hubo.',
  otro_pago: 'La regla publica 5 o 3. No dice cuál de los dos corresponde al sí.',
  anp: 'El cuadro publica 10, 7 o 5. No publica el nombre de cada nivel.',
  inecc: 'El cuadro publica 10, 7 o 5.',
  recarga: 'Después del 9 sigue el 12. No hay criterios 10 ni 11.',
  certificado: 'Con certificado FSC cambia el precio y, en cuenca alta, el tope de hectáreas.',
};

function criteriosDesdeVisita(plano: Record<string, string>) {
  const formaciones = String(plano.psa_formaciones || plano.zona_forestal || '').split(',').map((item) => item.trim()).filter((item) => item === 'templado' || item === 'tropical' || item === 'semiarida');
  const puntos: Record<string, string> = { templado: '8', tropical: '5', semiarida: '3' };
  return {
    cobertura: formaciones.length === 1 ? puntos[formaciones[0]] : '',
    tala: plano.tala === 'no' ? '8' : plano.tala === 'si' ? '5' : '',
    plagas: plano.plagas === 'no' ? '5' : plano.plagas === 'si' ? '3' : '',
    agua: plano.clase_agua === 'permanente' ? '10' : plano.clase_agua === 'intermitente' ? '7' : plano.clase_agua === 'ninguno' ? '5' : '',
  };
}

function coberturaDebajo(plano: Record<string, string>) {
  const minimos: Record<string, number> = { templado: 50, tropical: 40, semiarida: 40 };
  return Object.entries(minimos).some(([clave, minimo]) => {
    const texto = String(plano[`psa_${clave}_cobertura`] || '').trim().replace(',', '.');
    if (!texto) return false;
    const medida = Number(texto);
    return Number.isFinite(medida) && (medida < minimo || medida > 100);
  });
}

function sumaPsa(criterios: Record<string, string>) {
  if (CLAVES_PSA.some((clave) => !criterios[clave])) return null;
  return CLAVES_PSA.reduce((suma, clave) => suma + Number(criterios[clave]), 0);
}

function propuestaPsa(criterios: Record<string, string>, plano: Record<string, string>, superficie: string) {
  const alta = Number(String(plano.cuenca_alta || '').replace(',', '.'));
  const media = Number(String(plano.cuenca_media || '').replace(',', '.'));
  const cuencas = Number.isFinite(alta) && Number.isFinite(media) && alta >= 0 && media >= 0 && alta + media <= 100;
  const zona = !cuencas ? '' : alta > 50 && alta <= 100 ? 'alta' : media > 50 && media <= 100 ? 'media' : '';
  const elegido = criterios.certificado === '14' || criterios.certificado === '5';
  const fsc = criterios.certificado === '14';
  const tarifa = zona === 'alta' ? (fsc ? { tope: 450, precio: 3600 } : { tope: 400, precio: 3500 }) : zona === 'media' ? (fsc ? { tope: 300, precio: 1700 } : { tope: 300, precio: 1500 }) : null;
  const precio = elegido && tarifa ? tarifa.precio : null;
  const tope = zona === 'media' ? 300 : elegido && tarifa ? tarifa.tope : null;
  const ha = hectarea(superficie);
  const monto = precio != null && ha != null ? Math.round(ha * precio * 100) / 100 : null;
  const texto = !cuencas
    ? 'La visita todavía no tiene las dos partes de la cuenca.'
    : zona === 'alta'
      ? `Cuenca alta, prioridad 1. La visita midió ${alta} %.`
      : zona === 'media'
        ? `Media o baja, prioridad 2. La visita midió ${media} %.`
        : 'Ninguna parte supera 50 %. El tope de cuenca media o baja aplica cuando esa parte supera 50 %.';
  return { zona, tope, precio, monto, texto };
}

function dato(valor?: string | null) {
  const limpio = (valor || '').trim();
  return limpio || '—';
}

function fechaDe(valor?: string | null) {
  const [anio, mes, dia] = (valor || '').slice(0, 10).split('-');
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : '—';
}

function diaDeTramite() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Mexico_City', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
}

function marcaJuridica(valor?: string) {
  if (valor === 'procedente') return 'Procedente';
  if (valor === 'no_procedente') return 'No procedente';
  return '';
}

function DictamenTecnico({ solicitud, onCambio }: { solicitud: Solicitud; onCambio: (fila: Solicitud) => void }) {
  const [marca, setMarca] = useState('factible');
  const [superficie, setSuperficie] = useState(() => solicitud.programa === 'PSA' ? String(solicitud.validacion_superficie?.comprobada ?? '') : '');
  const [arbolada, setArbolada] = useState('');
  const [anp, setAnp] = useState('');
  const [permitido, setPermitido] = useState('');
  const [sobreposicion, setSobreposicion] = useState('');
  const [puntuacion, setPuntuacion] = useState('');
  const [conceptos, setConceptos] = useState<Record<string, string>>({});
  const [criteriosPsa, setCriteriosPsa] = useState<Record<string, string>>(() => solicitud.programa === 'PSA' ? criteriosDesdeVisita(medicionInicial(solicitud.informe_visita?.datos)) : {});
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const manejo = solicitud.programa === 'MFS';
  const pagos = solicitud.programa === 'PSA';
  const restauracion = solicitud.programa === 'RHF';
  const planoPsa = pagos ? medicionInicial(solicitud.informe_visita?.datos) : {};
  const suma = pagos ? sumaPsa(criteriosPsa) : null;
  const sinCobertura = pagos && coberturaDebajo(planoPsa);
  useEffect(() => {
    if (sinCobertura && marca === 'factible') setMarca('no_factible');
  }, [sinCobertura, marca]);
  const conceptosRhf = [
    ['modalidad_uno', 'Restauración integral, modalidad 1'],
    ['modalidad_dos', 'Restauración integral, modalidad 2'],
    ['bosques_agua', 'Bosques de Agua'],
    ['preservacion', 'Preservación de reforestaciones'],
  ] as const;
  const guardado = solicitud.archivos.find((item) => item.clase === 'dictamen_tecnico');
  const superficieRhf = restauracion ? superficieFactibleRestauracion(solicitud.datos_tecnicos, conceptos) : null;
  const superficieEfectiva = superficieRhf ?? superficie;
  const propuesta = pagos ? propuestaPsa(criteriosPsa, planoPsa, superficieEfectiva) : null;
  const factible = hectarea(superficieEfectiva);
  const referencia = hectarea(solicitud.validacion_superficie?.comprobada) ?? hectarea(solicitud.validacion_superficie?.declarada);
  const excluidas = factible != null && referencia != null && factible < referencia ? Math.round((referencia - factible) * 1000) / 1000 : null;

  async function guardar(evento: FormEvent) {
    evento.preventDefault();
    setError('');
    setOcupado(true);
    try {
      const datos = new FormData();
      datos.set('marca', marca);
      datos.set('superficie_factible', superficieEfectiva);
      datos.set('justificacion_superficie', excluidas != null ? String(excluidas) : '');
      if (manejo) {
        datos.set('superficie_arbolada', arbolada);
        datos.set('anp_federal', anp);
        datos.set('aprovechamiento_permitido', permitido);
        datos.set('sobreposicion_gabinete', sobreposicion);
      }
      if (manejo) datos.set('puntuacion', puntuacion);
      if (pagos) {
        if (suma == null) throw new Error('Faltan los criterios del cuadro de puntos');
        if (sinCobertura && marca === 'factible') throw new Error('La cobertura está debajo del mínimo. La marca solo puede ser No factible');
        if (propuesta?.tope != null && factible != null && factible > propuesta.tope && marca === 'factible') throw new Error('La superficie factible no puede superar el tope de la zona de cuenca');
        datos.set('puntuacion', String(suma));
        datos.set('conceptos', JSON.stringify(criteriosPsa));
      }
      if (restauracion) datos.set('conceptos', JSON.stringify(conceptos));
      onCambio(await apiTramite<Solicitud>(`/solicitudes/${solicitud.id}/dictamen-tecnico`, { method: 'POST', body: datos }));
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo guardar el dictamen');
    } finally {
      setOcupado(false);
    }
  }

  if (solicitud.dictamen_tecnico) {
    return (
      <section className="bloque">
        <h2>Dictamen técnico</h2>
        <p className="nota">{solicitud.dictamen_tecnico === 'factible' ? 'Factible.' : 'No factible.'}</p>
        {solicitud.dictamen_superficie ? <dl><FilaLectura etiqueta="Superficie técnicamente factible" valor={solicitud.dictamen_superficie.superficie_factible != null ? `${solicitud.dictamen_superficie.superficie_factible} ha` : 'No disponible'} />{solicitud.dictamen_superficie.puntuacion != null ? <FilaLectura etiqueta="Puntuación" valor={String(solicitud.dictamen_superficie.puntuacion)} /> : null}{solicitud.dictamen_superficie.zona ? <FilaLectura etiqueta="Zona de cuenca" valor={solicitud.dictamen_superficie.zona === 'alta' ? 'Cuenca alta, prioridad 1' : 'Media o baja, prioridad 2'} /> : null}{solicitud.dictamen_superficie.tope ? <FilaLectura etiqueta="Tope de la zona" valor={`${solicitud.dictamen_superficie.tope} ha`} /> : null}{solicitud.dictamen_superficie.precio ? <FilaLectura etiqueta="Precio" valor={`${solicitud.dictamen_superficie.precio} pesos por hectárea`} /> : null}{solicitud.dictamen_superficie.monto ? <FilaLectura etiqueta="Monto propuesto" valor={`${solicitud.dictamen_superficie.monto} pesos`} /> : null}{solicitud.dictamen_superficie.criterios ? Object.entries(solicitud.dictamen_superficie.criterios).map(([clave, puntos]) => <FilaLectura key={clave} etiqueta={NOMBRES_PSA[clave] || clave} valor={String(puntos)} />) : null}<FilaLectura etiqueta="Fundamentación" valor={solicitud.dictamen_superficie.fundamentacion || 'No disponible'} /><FilaLectura etiqueta="Ajustes y exclusiones" valor={solicitud.dictamen_superficie.justificacion || 'Sin ajustes registrados'} /><FilaLectura etiqueta="Excepciones" valor={solicitud.dictamen_superficie.excepciones || 'Sin excepciones registradas'} /></dl> : null}
        {manejo && solicitud.dictamen_superficie ? <TablaParametros id={solicitud.id} programa={solicitud.programa} medicion={{
          superficie_arbolada: solicitud.dictamen_superficie.superficie_arbolada || '',
          anp_federal: solicitud.dictamen_superficie.anp_federal || '',
          aprovechamiento_permitido: solicitud.dictamen_superficie.aprovechamiento_permitido || '',
          sobreposicion: solicitud.dictamen_superficie.sobreposicion || '',
        }} /> : null}
        {guardado ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${guardado.id}`)}>Dictamen técnico</button> : null}
        <p className="nota" style={{ marginTop: 12 }}>La lista de espera la registra el comité.</p>
      </section>
    );
  }

  if (solicitud.dictamen_juridico !== 'procedente') {
    return (
      <section className="bloque">
        <h2>Dictamen técnico</h2>
        <p className="nota">El dictamen jurídico es no procedente. El dictamen técnico no se registra.</p>
      </section>
    );
  }

  return (
    <form className="bloque" onSubmit={guardar}>
      <h2>Dictamen técnico</h2>
      <p className="nota">{manejo ? 'En esta pantalla se revisan la superficie arbolada, el área natural protegida y la sobreposición del estudio. El dictamen se genera al registrar la factibilidad.' : 'El dictamen se genera al registrar la factibilidad. La superficie factible sale del polígono de la visita, de la superficie comprobada y del diagnóstico de la delegación.'}</p>
      {manejo ? <div className="medicion" style={{ marginTop: 14 }}>
        <label className="campo">Superficie arbolada factible (ha)<input type="number" min="0" step="any" value={arbolada} onChange={(evento) => setArbolada(evento.target.value)} /></label>
        <label className="campo">ANP federal<select value={anp} onChange={(evento) => setAnp(evento.target.value)}><option value="">Sin registrar</option><option value="no">No</option><option value="si">Sí</option></select></label>
        <label className="campo">El aprovechamiento está permitido<select value={permitido} onChange={(evento) => setPermitido(evento.target.value)}><option value="">Sin registrar</option><option value="no">No</option><option value="si">Sí</option></select></label>
        <label className="campo">Sobreposición con otro predio o programa<select value={sobreposicion} onChange={(evento) => setSobreposicion(evento.target.value)}><option value="">Sin registrar</option><option value="no">No</option><option value="si">Sí</option></select></label>
        <TablaParametros id={solicitud.id} programa={solicitud.programa} medicion={{
          superficie_arbolada: arbolada, anp_federal: anp, aprovechamiento_permitido: permitido, sobreposicion,
        }} />
      </div> : null}
      {manejo ? <label className="campo" style={{ marginTop: 14 }}>Puntuación de gabinete, de 0 a 100<input type="number" min="0" max="100" step="1" value={puntuacion} onChange={(evento) => setPuntuacion(evento.target.value)} required /></label> : null}
      {pagos ? <div className="medicion" style={{ marginTop: 14 }}>
        <p className="nota" style={{ gridColumn: '1 / -1' }}>Cada criterio usa solo el puntaje publicado. La suma no pasa de 100. No hay criterios 10 ni 11. La visita, el polígono y la tabla de parámetros siguen arriba.</p>
        {CLAVES_PSA.map((clave) => <label key={clave} className="campo">{NOMBRES_PSA[clave]}<select value={criteriosPsa[clave] || ''} onChange={(evento) => setCriteriosPsa((actual) => ({ ...actual, [clave]: evento.target.value }))} required><option value="">Sin registrar</option>{OPCIONES_PSA[clave].map(([valor, texto]) => <option key={valor} value={valor}>{texto}</option>)}</select>{AYUDA_PSA[clave] ? <span className="nota">{AYUDA_PSA[clave]}</span> : null}</label>)}
        <label className="campo">Puntuación<input value={suma == null ? '' : String(suma)} readOnly /><span className="nota">Suma de los criterios, con tope de 100.</span></label>
        <label className="campo">Zona de cuenca<input value={propuesta?.texto || ''} readOnly /></label>
        <label className="campo">Tope de la zona (ha)<input value={propuesta?.tope ?? ''} readOnly /><span className="nota">Cuenca alta: 400 ha, o 450 con certificado. Media o baja: 300 ha.</span></label>
        <label className="campo">Precio por hectárea<input value={propuesta?.precio ?? ''} readOnly /><span className="nota">Alta: 3,500 pesos, o 3,600 con certificado. Media o baja: 1,500, o 1,700 con certificado.</span></label>
        <label className="campo">Monto propuesto<input value={propuesta?.monto ?? ''} readOnly /><span className="nota">Superficie factible por el precio de la zona. No significa que ya haya presupuesto.</span></label>
        {sinCobertura ? <p className="aviso" style={{ gridColumn: '1 / -1' }}>La cobertura medida está debajo del mínimo de su formación. La marca solo puede ser No factible.</p> : null}
      </div> : null}
      {restauracion ? <div className="medicion" style={{ marginTop: 14 }}>{conceptosRhf.map(([clave, titulo]) => <label key={clave} className="campo">{titulo}<select value={conceptos[clave] || ''} onChange={(evento) => setConceptos((actual) => ({ ...actual, [clave]: evento.target.value }))}><option value="">Sin registrar</option><option value="factible">Factible</option><option value="no_factible">No factible</option></select></label>)}</div> : null}
      <div className="grupo" style={{ marginTop: 14 }}>
        <label className="campo">Superficie técnicamente factible (ha)<input type="number" min="0" step="any" value={superficieEfectiva} onChange={(evento) => setSuperficie(evento.target.value)} readOnly={restauracion} required={marca === 'factible'} />{restauracion ? <p className="nota">Suma de las hectáreas pedidas en los conceptos marcados Factible.</p> : null}{pagos ? <p className="nota">La visita propone la superficie comprobada. Se puede corregir y no puede pasar del tope de la zona.</p> : null}</label>
        {excluidas != null ? <label className="campo">Superficies excluidas (ha)<input type="number" min="0" step="any" value={excluidas} readOnly /></label> : null}
        <div className="campo">Marca
          <div className="opciones">
            <label className="opcion"><input type="radio" name="marca-tecnica" checked={marca === 'factible'} disabled={sinCobertura} onChange={() => setMarca('factible')} /> Factible</label>
            <label className="opcion"><input type="radio" name="marca-tecnica" checked={marca === 'no_factible'} onChange={() => setMarca('no_factible')} /> No factible</label>
          </div>
        </div>
      </div>
      {error ? <p className="aviso" style={{ marginTop: 12 }}>{error}</p> : null}
      <button className="btn btn-primary" type="submit" disabled={ocupado} style={{ marginTop: 16 }}>Registrar dictamen</button>
    </form>
  );
}

function DictamenJuridico({ solicitud, marcas, onCambio }: { solicitud: Solicitud; marcas: Record<number, MarcaDoc>; onCambio: (fila: Solicitud) => void }) {
  const [marca, setMarca] = useState('procedente');
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const guardado = solicitud.archivos.find((item) => item.clase === 'fo_pb_505');
  const hayTache = hayTacheEn(solicitud, marcas, true);

  async function guardar(evento: FormEvent) {
    evento.preventDefault();
    const fallo = validarMarcas(solicitud, marcas, marca === 'procedente' ? 'procedente' : 'libre', true);
    if (fallo) {
      setError(fallo);
      return;
    }
    setError('');
    setOcupado(true);
    try {
      const datos = new FormData();
      datos.set('procede', marca);
      datos.set('documentos', JSON.stringify(cuerpoMarcas(solicitud, marcas, true)));
      onCambio(await apiTramite<Solicitud>(`/solicitudes/${solicitud.id}/dictamen-juridico`, { method: 'POST', body: datos }));
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo guardar el dictamen');
    } finally {
      setOcupado(false);
    }
  }

  if (solicitud.estado !== 'recibida') {
    return (
      <section className="bloque">
        <h2>Dictamen jurídico</h2>
        <p className="nota">{marcaJuridica(solicitud.dictamen_juridico) || 'Registrado'}.</p>
        {(solicitud.revision_juridica || []).filter((item) => !item.correcto).map((item) => (
          <p key={item.archivo_id} className="nota" style={{ marginTop: 8 }}>{item.titulo || 'Documento'}: {item.nota}</p>
        ))}
        {guardado ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${guardado.id}`)}>Dictamen jurídico</button> : null}
      </section>
    );
  }

  return (
    <form className="bloque" onSubmit={guardar}>
      <h2>Dictamen jurídico</h2>
      <p className="nota">En esta pantalla se revisan la Solicitud Única, el registro de la persona y la documentación legal. El dictamen se genera al registrar la procedencia.</p>
      <div className="grupo" style={{ marginTop: 14 }}>
        <div className="campo">Marca
          <div className="opciones">
            <label className="opcion"><input type="radio" name="marca" checked={marca === 'procedente'} onChange={() => setMarca('procedente')} /> Procedente</label>
            <label className="opcion"><input type="radio" name="marca" checked={marca === 'no_procedente'} onChange={() => setMarca('no_procedente')} /> No procedente</label>
          </div>
        </div>
      </div>
      {error ? <p className="aviso" style={{ marginTop: 12 }}>{error}</p> : null}
      <button className="btn btn-primary" type="submit" disabled={ocupado || (marca === 'procedente' && hayTache)} style={{ marginTop: 16 }}>Registrar dictamen</button>
    </form>
  );
}

function ComprobanteRecepcion({ solicitud, marcas, fechaCierre, onCambio }: { solicitud: Solicitud; marcas: Record<number, MarcaDoc>; fechaCierre?: string | null; onCambio: (fila: Solicitud) => void }) {
  const [observaciones, setObservaciones] = useState('');
  const [visita, setVisita] = useState('');
  const [correccion, setCorreccion] = useState('');
  const [error, setError] = useState('');
  const [marcarCita, setMarcarCita] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const hoy = diaDeTramite();
  const hayTache = hayTacheEn(solicitud, marcas);
  const plazo = fechaCierre ? ` La fecha límite es el cierre de la convocatoria, el ${fechaDe(fechaCierre)}.` : ' La fecha límite es el cierre de la convocatoria.';

  async function guardar(evento: FormEvent) {
    evento.preventDefault();
    const fallo = validarMarcas(solicitud, marcas, 'recibir');
    if (fallo || !visita) {
      setError(fallo || 'Falta la fecha de la visita.');
      setMarcarCita(!visita);
      return;
    }
    if (visita < hoy) {
      setError('La fecha de la visita es hoy o un día posterior.');
      setMarcarCita(true);
      return;
    }
    setMarcarCita(false);
    setError('');
    setOcupado(true);
    try {
      onCambio(await apiTramite<Solicitud>(`/solicitudes/${solicitud.id}/comprobante`, {
        method: 'POST',
        body: JSON.stringify({
          observaciones,
          fecha_visita: visita,
          documentos: cuerpoMarcas(solicitud, marcas),
        }),
      }));
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo guardar el comprobante');
    } finally {
      setOcupado(false);
    }
  }

  async function devolver(evento: FormEvent) {
    evento.preventDefault();
    const fallo = validarMarcas(solicitud, marcas, 'correccion');
    const hayNotas = [PREDIO_ID, ...archivosVisibles(solicitud).map((archivo) => archivo.id)].some((id) => marcas[id]?.correcto === false && (marcas[id]?.nota || '').trim());
    if (fallo || (!correccion.trim() && !hayNotas)) {
      setError(fallo || 'Escribe las observaciones.');
      return;
    }
    setError('');
    setOcupado(true);
    try {
      onCambio(await apiTramite<Solicitud>(`/solicitudes/${solicitud.id}/correccion`, {
        method: 'POST',
        body: JSON.stringify({ correccion, documentos: cuerpoMarcas(solicitud, marcas) }),
      }));
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo pedir la corrección');
    } finally {
      setOcupado(false);
    }
  }

  if (solicitud.estado === 'subsanacion') {
    return (
      <section className="bloque">
        <h2>Corrección pedida</h2>
        <DetalleCorreccion correccion={solicitud.correccion} revision={solicitud.revision_delegacion} fecha={solicitud.fecha_limite_subsanacion} />
      </section>
    );
  }

  if (solicitud.estado === 'recibida') {
    return (
      <section className="bloque">
        <h2>Comprobante</h2>
        <div className="grupo">
          <p className="nota"><strong>Predio.</strong> {dato(solicitud.nombre_predio)}</p>
          <p className="nota"><strong>Municipio.</strong> {dato(solicitud.municipio)}</p>
          <p className="nota"><strong>Folio.</strong> {dato(solicitud.folio)}</p>
          <p className="nota"><strong>Quien recibe.</strong> {dato(solicitud.quien_recibio)}</p>
          <p className="nota"><strong>Fecha.</strong> {fechaDe(solicitud.fecha_recepcion)}</p>
          <p className="nota"><strong>Observaciones.</strong> {dato(solicitud.observaciones)}</p>
          <p className="nota"><strong>Lugar de la visita.</strong> {dato(solicitud.lugar_visita)}</p>
          <p className="nota"><strong>Fecha de la visita.</strong> {fechaDe(solicitud.fecha_visita)}</p>
        </div>
      </section>
    );
  }

  if (solicitud.estado !== 'enviada') return null;

  return (
    <>
      <form className="bloque" onSubmit={guardar}>
        <h2>Comprobante</h2>
        <p className="nota">Al guardarlo queda el folio del programa y del año. Quien solicitó ya solo consulta. No abre el dictamen jurídico.</p>
        <div className="grupo" style={{ marginTop: 14 }}>
          <label className={marcarCita && (!visita || visita < hoy) ? 'campo campo-falta' : 'campo'}>Fecha de la visita<input type="date" min={hoy} value={visita} onChange={(evento) => { setVisita(evento.target.value); setMarcarCita(false); }} required /></label>
          <label className="campo">Observaciones<textarea value={observaciones} onChange={(evento) => setObservaciones(evento.target.value)} /></label>
        </div>
        <button className="btn btn-primary" type="submit" disabled={ocupado || hayTache} style={{ marginTop: 14 }}>Guardar comprobante</button>
      </form>
      <form className="bloque" onSubmit={devolver}>
        <h2>Pedir corrección</h2>
        <p className="nota">{`La solicitud regresa a quien la envió. El folio no se asigna.${plazo}`}</p>
        <div className="grupo" style={{ marginTop: 14 }}>
          <label className="campo">Observaciones<textarea value={correccion} onChange={(evento) => setCorreccion(evento.target.value)} /></label>
        </div>
        <button className="btn btn-outline" type="submit" disabled={ocupado} style={{ marginTop: 14 }}>Pedir corrección</button>
      </form>
      {error ? <p className="aviso" style={{ marginTop: 12 }}>{error}</p> : null}
    </>
  );
}

function FilaLectura({ etiqueta, valor, larga }: { etiqueta: string; valor: string; larga?: boolean }) {
  return <div className={larga ? 'review-row larga' : 'review-row'}><dt>{etiqueta}</dt><dd>{valor}</dd></div>;
}

function etiquetaPapel(papel: string) {
  if (papel === 'denominacion') return 'Denominación o razón social';
  const fila = FILAS_PERSONA.find((item) => item.papel === papel);
  if (fila) return fila.etiqueta;
  const conocido = [...PAPELES.persona_fisica, ...PAPELES.persona_juridica, ...PAPELES.nucleo_agrario, ...CARTA].find((item) => item.papel === papel);
  return conocido?.etiqueta || papel;
}

function archivosVisibles(solicitud: Solicitud) {
  const solicitante = leerCuenta()?.clase === 'solicitante';
  return solicitud.archivos.filter((archivo) => {
    if (archivo.clase === 'evidencia_visita') return false;
    if (!solicitante && (archivo.clase === 'acuse' || archivo.clase === 'acuse_recepcion')) return false;
    return true;
  });
}

function papelesJuridicos(solicitud: Solicitud): Archivo[] {
  const formatos = (solicitud.formatos || []).map((archivo) => ({
    id: archivo.id,
    clase: archivo.titulo.includes('502') ? 'fo_pb_502_llenado' : 'fo_pb_501_llenado',
    nombre: archivo.nombre,
    titulo: archivo.titulo,
    persona_id: null,
  }));
  const vistos = new Set(formatos.map((archivo) => archivo.id));
  const papeles = [...formatos, ...solicitud.archivos.filter((archivo) => CLASES_JURIDICAS.has(archivo.clase) && !vistos.has(archivo.id))];
  return papeles.sort((a, b) => ORDEN_JURIDICO.indexOf(a.clase) - ORDEN_JURIDICO.indexOf(b.clase));
}

function hayTacheEn(solicitud: Solicitud, marcas: Record<number, MarcaDoc>, soloJuridico = false) {
  const archivos = soloJuridico ? papelesJuridicos(solicitud) : archivosVisibles(solicitud);
  return (!soloJuridico && marcas[PREDIO_ID]?.correcto === false) || archivos.some((archivo) => marcas[archivo.id]?.correcto === false);
}

function validarMarcas(solicitud: Solicitud, marcas: Record<number, MarcaDoc>, modo: 'correccion' | 'recibir' | 'procedente' | 'libre', soloJuridico = false) {
  const archivos = soloJuridico ? papelesJuridicos(solicitud) : archivosVisibles(solicitud);
  const apartados = [...(soloJuridico ? [] : [{ id: PREDIO_ID, nombre: 'el predio' }]), ...archivos.map((archivo) => ({ id: archivo.id, nombre: archivo.titulo || archivo.nombre }))];
  for (const apartado of apartados) {
    const marca = marcas[apartado.id];
    if (!marca || typeof marca.correcto !== 'boolean') return soloJuridico ? 'Falta marcar la documentación legal.' : apartado.id === PREDIO_ID ? 'Falta marcar el predio.' : 'Falta marcar cada documento.';
    if (!marca.correcto && !(marca.nota.trim() || marca.nota_subsanacion?.trim())) return `Escribe las observaciones de ${apartado.nombre}.`;
    if (!marca.correcto && modo === 'recibir') return 'Hay apartados marcados con tache. Esos se envían con Pedir corrección.';
    if (!marca.correcto && modo === 'procedente') return 'Un dictamen procedente no lleva apartados marcados con tache.';
  }
  return '';
}

function cuerpoMarcas(solicitud: Solicitud, marcas: Record<number, MarcaDoc>, soloJuridico = false) {
  const archivos = soloJuridico ? papelesJuridicos(solicitud) : archivosVisibles(solicitud);
  return [
    ...(soloJuridico ? [] : [{ archivo_id: PREDIO_ID, correcto: Boolean(marcas[PREDIO_ID]?.correcto), nota: marcas[PREDIO_ID]?.nota || '', nota_subsanacion: marcas[PREDIO_ID]?.nota_subsanacion || '', version: marcas[PREDIO_ID]?.version || 0 }]),
    ...archivos.map((archivo) => ({
      archivo_id: archivo.id,
      correcto: Boolean(marcas[archivo.id]?.correcto),
      nota: marcas[archivo.id]?.nota || '',
      nota_subsanacion: marcas[archivo.id]?.nota_subsanacion || '', version: marcas[archivo.id]?.version || 0,
    })),
  ];
}

function ValidacionDeSuperficie({ solicitud, fechaCierre, onCambio }: { solicitud: Solicitud; fechaCierre?: string | null; onCambio?: (fila: Solicitud) => void }) {
  const cuenta = leerCuenta();
  const editable = cuenta?.clase === 'personal' && cuenta.puesto === 'delegacion' && cuenta.delegacion === solicitud.delegacion && solicitud.estado === 'recibida';
  const [validacion, setValidacion] = useState(solicitud.validacion_superficie || null);
  const [comprobada, setComprobada] = useState(validacion?.comprobada || '');
  const [observaciones, setObservaciones] = useState(validacion?.observaciones || '');
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const [vista, setVista] = useState(validacion);
  const [calculando, setCalculando] = useState(false);
  const [errorCalculo, setErrorCalculo] = useState('');
  const [evidencias, setEvidencias] = useState(solicitud.archivos.filter((archivo) => archivo.clase === 'evidencia_visita'));
  const [minuta, setMinuta] = useState(solicitud.minuta_visita || null);
  const [versionInforme, setVersionInforme] = useState(solicitud.informe_visita?.version || 0);
  const [vertices, setVertices] = useState<Vertice[]>(solicitud.vertices || []);
  const [partes, setPartes] = useState<{ shp?: File; shx?: File; dbf?: File }>({});
  const [pideCorreccion, setPideCorreccion] = useState(false);
  const [correccion, setCorreccion] = useState('');
  const [errorCorreccion, setErrorCorreccion] = useState('');
  const [medicion, setMedicion] = useState(() => medicionInicial(solicitud.informe_visita?.datos));

  useEffect(() => {
    if (!editable || comprobada.trim() === (validacion?.comprobada || '')) {
      setVista(validacion);
      setCalculando(false);
      setErrorCalculo('');
      return;
    }
    let activa = true;
    setVista(null);
    setCalculando(true);
    setErrorCalculo('');
    const temporizador = window.setTimeout(() => {
      apiTramite<ValidacionSuperficie>(`/solicitudes/${solicitud.id}/validacion-superficie/calcular`, {
        method: 'POST', body: JSON.stringify({ comprobada: comprobada.trim() || null }),
      }).then((fila) => { if (activa) setVista(fila); })
        .catch((causa) => { if (activa) setErrorCalculo(causa instanceof Error ? causa.message : 'No se pudo calcular'); })
        .finally(() => { if (activa) setCalculando(false); });
    }, 300);
    return () => { activa = false; window.clearTimeout(temporizador); };
  }, [comprobada, editable, solicitud.id, validacion]);

  const declarada = validacion?.declarada;
  const resultados: Record<ValidacionSuperficie['resultado'], string> = {
    coincidente: 'Coincidente', deficit: 'Déficit', excedente: 'Excedente',
    pendiente: 'Pendiente de comprobación', no_comparable: 'No comparable',
  };

  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const enviados = new FormData(formulario);
    const piezas = [partes.shp, partes.shx, partes.dbf].filter(Boolean).length;
    if (piezas > 0 && piezas < 3) {
      setError('El shapefile va en tres archivos: .shp, .shx y .dbf.');
      return;
    }
    if (piezas === 0 && vertices.length < 3) {
      setError('Marca el polígono en el mapa o sube el shapefile.');
      return;
    }
    setError('');
    setOcupado(true);
    try {
      if (piezas === 3 && partes.shp && partes.shx && partes.dbf) {
        const poligono = new FormData();
        poligono.set('shp', partes.shp);
        poligono.set('shx', partes.shx);
        poligono.set('dbf', partes.dbf);
        await apiTramite(`/solicitudes/${solicitud.id}/informe-visita/shapefile`, { method: 'POST', body: poligono });
      } else {
        await apiTramite(`/solicitudes/${solicitud.id}/informe-visita/poligono`, { method: 'POST', body: JSON.stringify({ vertices }) });
      }
      setPartes({});
      const fila = await apiTramite<ValidacionSuperficie>(`/solicitudes/${solicitud.id}/validacion-superficie`, {
        method: 'PUT', body: JSON.stringify({ comprobada: comprobada.trim() || null, observaciones }),
      });
      setValidacion({ ...fila, responsable_nombre: fila.responsable_nombre || validacion?.responsable_nombre });
      setComprobada(fila.comprobada || '');
      setObservaciones(fila.observaciones);
      const pdf = enviados.get('archivo');
      let documentos = solicitud.informe_visita?.documentos || [];
      if (pdf instanceof File && pdf.size) {
        const prueba = new FormData();
        prueba.set('archivo', pdf);
        const actualizada = await apiTramite<Solicitud>(`/solicitudes/${solicitud.id}/validacion-superficie/evidencia`, { method: 'POST', body: prueba });
        const pruebas = actualizada.archivos.filter((archivo) => archivo.clase === 'evidencia_visita');
        setEvidencias(pruebas);
        documentos = [...new Set([...documentos, ...pruebas.map((archivo) => archivo.id)])];
      }
      const informe = await apiTramite<{ informe: { version: number }; documentos: { id: number; nombre: string; titulo: string; clase: string }[] }>(`/solicitudes/${solicitud.id}/informe-visita`, {
        method: 'PUT',
        body: JSON.stringify({
          version: versionInforme,
          estado: 'borrador',
          fecha_visita: solicitud.programa === 'MFS' ? null : new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Mexico_City', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()),
          tecnico: cuenta?.nombre || '',
          observaciones,
          datos: datosInforme(solicitud.programa, medicion, solicitud.datos_tecnicos || {}),
          documentos,
        }),
      });
      setVersionInforme(informe.informe.version);
      setMinuta(informe.documentos.find((documento) => documento.clase === 'minuta_visita') || minuta);
      formulario.reset();
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo guardar la visita');
    } finally { setOcupado(false); }
  }

  async function pedirCorreccionVisita() {
    if (!correccion.trim()) {
      setErrorCorreccion('Escribe la corrección de la visita.');
      return;
    }
    setErrorCorreccion('');
    setOcupado(true);
    try {
      const fila = await apiTramite<Solicitud>(`/solicitudes/${solicitud.id}/correccion`, {
        method: 'POST',
        body: JSON.stringify({ correccion, origen: 'visita' }),
      });
      onCambio?.(fila);
    } catch (causa) {
      setErrorCorreccion(causa instanceof Error ? causa.message : 'No se pudo pedir la corrección');
    } finally {
      setOcupado(false);
    }
  }

  const plazo = fechaCierre ? ` La fecha límite es el cierre de la convocatoria, el ${fechaDe(fechaCierre)}.` : ' La fecha límite es el cierre de la convocatoria.';

  return <article className="review-card validacion-superficie" style={{ gridColumn: '1 / -1' }}>
    <div className="review-header"><h3>Validación técnica de superficie</h3></div>
    <div className="review-body">
      <dl className="validacion-resumen">
        <FilaLectura etiqueta="Superficie declarada por el interesado" valor={declarada != null ? `${declarada} ha` : 'No disponible'} />
        <FilaLectura etiqueta="Superficie geográfica calculada" valor={validacion?.geografica != null ? `${validacion.geografica} ha` : 'No disponible'} />
        <FilaLectura etiqueta="Diferencia" valor={vista?.diferencia != null ? `${vista.diferencia} ha` : 'No disponible'} />
        <FilaLectura etiqueta="Diferencia porcentual" valor={vista?.porcentaje != null ? `${vista.porcentaje} %` : 'No disponible'} />
        <FilaLectura etiqueta="Variación con signo" valor={vista?.variacion != null ? `${vista.variacion} ha` : 'No disponible'} />
        <FilaLectura etiqueta="Variación porcentual con signo" valor={vista?.variacion_porcentual != null ? `${vista.variacion_porcentual} %` : 'No disponible'} />
        <FilaLectura etiqueta="Resultado" valor={calculando ? 'Calculando…' : vista ? resultados[vista.resultado] : 'No disponible'} />
      </dl>
      {solicitud.programa === 'MFS' ? <p className="nota">Manejo Forestal Sustentable no tiene visita presencial. El polígono del estudio lo entrega quien solicita con el técnico externo. El área técnica lo revisa en gabinete al dictaminar.</p> : <>
      <HectareasSolicitud programa={solicitud.programa} datos={solicitud.datos_tecnicos || {}} tipo={solicitud.tipo} geografica={validacion?.geografica || (solicitud.tiene_poligono ? String(solicitud.superficie_ha) : null)} />
      {editable ? <form className="validacion-forma" onSubmit={guardar}>
        <div className="part-heading"><strong>Medición de la visita</strong></div>
        <p className="nota">{solicitud.programa === 'PSA' ? 'La delegación marca cada formación forestal presente en el predio y anota su cobertura arbolada. La cuenca se anota una vez para todo el predio. El shapefile solo aporta el contorno y las hectáreas geográficas.' : solicitud.programa === 'RHF' ? 'La delegación anota la cobertura del predio y, en cada año de preservación, la zona climática y la sobrevivencia. Los polígonos de restauración se dibujan dentro del polígono de la solicitud.' : solicitud.programa === 'PS' ? 'La delegación anota el concepto I una vez y la sobrevivencia de cada año de mantenimiento. El shapefile solo aporta el contorno y las hectáreas geográficas.' : 'La delegación mide la densidad, la edad y la cobertura de bosque natural en cada tipo de terreno que declaró la solicitud y en cada zona forestal de ese tipo. El shapefile solo aporta el contorno y las hectáreas geográficas.'}</p>
        <MedicionCampos programa={solicitud.programa} medicion={medicion} datosTecnicos={solicitud.datos_tecnicos || {}} limite={solicitud.poligono_solicitante?.vertices?.length ? solicitud.poligono_solicitante.vertices : (solicitud.vertices || [])} municipio={solicitud.municipio} onChange={setMedicion} />
        <TablaParametros id={solicitud.id} programa={solicitud.programa} medicion={medicion} />
        <label className="campo">Superficie comprobada (ha)<input type="number" min="0" step="any" value={comprobada} onChange={e => setComprobada(e.target.value)} /></label>
        <label className="campo">Observaciones técnicas<textarea value={observaciones} required={vista?.resultado === 'deficit' || vista?.resultado === 'excedente'} onChange={e => setObservaciones(e.target.value)} /></label>
        <div className="part-heading"><strong>Polígono de la visita</strong></div>
        <MapaPoligono className="mapa" vertices={vertices} municipio={solicitud.municipio} onChange={(lista) => { setVertices(lista); setPartes({}); }} />
        <div className="mapa-acciones">
          <button type="button" className="btn btn-outline" onClick={() => { setVertices((lista) => lista.slice(0, -1)); setPartes({}); }}>Quitar último punto</button>
          <BotonShapefile partes={partes} onPartes={setPartes} onVertices={setVertices} onError={setError} />
        </div>
        <label className="campo">Evidencia o diagnóstico de visita (PDF)<input name="archivo" type="file" accept="application/pdf,.pdf" /></label>
        <button type="submit" className="btn btn-primary" disabled={ocupado || calculando || !!errorCalculo}>Guardar visita</button>
        {errorCalculo ? <p className="aviso">{errorCalculo}</p> : null}
        {error ? <p className="aviso">{error}</p> : null}
      </form> : <dl>
        <FilaLectura etiqueta="Comprobada" valor={validacion?.comprobada != null ? `${validacion.comprobada} ha` : 'No disponible'} />
        <FilaLectura etiqueta="Observaciones" valor={validacion?.observaciones || 'Sin observaciones'} />
      </dl>}
      {editable || !solicitud.informe_visita ? null : <>
        {textoDesdePlano(solicitud.programa, medicion) ? <p className="nota">{textoDesdePlano(solicitud.programa, medicion)}</p> : null}
        <TablaParametros id={solicitud.id} programa={solicitud.programa} medicion={medicion} />
      </>}
      </>}
      {editable && solicitud.programa !== 'MFS' && !solicitud.dictamen_juridico ? (
        <div className="correccion-visita">
          <div className="doc-fila">
            <p className="nombre-doc">Corrección de la visita</p>
            <div className="doc-marca">
              <button type="button" className={pideCorreccion ? 'marca ok' : 'marca'} aria-label="Activar corrección de la visita" onClick={() => setPideCorreccion((activa) => !activa)}>✓</button>
            </div>
          </div>
          {pideCorreccion ? (
            <>
              <p className="nota">{`La solicitud regresa a quien la envió. El folio y la visita se conservan. Los documentos ya aceptados permanecen aceptados.${plazo}`}</p>
              <label className="campo">Observaciones<textarea value={correccion} onChange={(evento) => setCorreccion(evento.target.value)} /></label>
              <button type="button" className="btn btn-outline" disabled={ocupado} onClick={pedirCorreccionVisita}>Pedir corrección</button>
              {errorCorreccion ? <p className="aviso">{errorCorreccion}</p> : null}
            </>
          ) : null}
        </div>
      ) : null}
      {evidencias.map((archivo) => <button key={archivo.id} type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${archivo.id}`)}>{archivo.nombre}</button>)}
      {minuta ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${minuta.id}`)}>Minuta de visita</button> : null}
      {validacion?.responsable_id ? <p className="nota">Responsable: {validacion.responsable_nombre || 'Nombre no disponible'} · Fecha: {validacion.fecha_validacion ? new Intl.DateTimeFormat('es-MX', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Mexico_City', timeZoneName: undefined }).format(new Date(validacion.fecha_validacion)) + ' (Ciudad de México)' : 'No disponible'}</p> : null}
      {validacion?.historial?.length ? <details><summary>Historial de validaciones</summary>{validacion.historial.map((item, indice) => <p key={indice}>Superficie: {item.comprobada ?? 'No disponible'} ha · Observaciones: {item.observaciones || 'Sin observaciones'} · Responsable: {item.responsable_nombre || 'Nombre no disponible'} · {item.fecha_validacion ? new Intl.DateTimeFormat('es-MX', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Mexico_City' }).format(new Date(item.fecha_validacion)) + ' (Ciudad de México)' : 'Fecha no disponible'}</p>)}</details> : null}
    </div>
  </article>;
}

export function Lectura({ solicitud, convocatoria, marcas, onMarca, onNota, onCambio, alcance }: { solicitud: Solicitud; convocatoria: Convocatoria; marcas?: Record<number, MarcaDoc>; onMarca?: (archivoId: number, correcto: boolean) => void; onNota?: (archivoId: number, nota: string) => void; onCambio?: (fila: Solicitud) => void; alcance?: 'juridico' | 'tecnico' }) {
  const dictamen = esDictamen(leerCuenta()?.puesto);
  const etiqueta = ETIQUETAS.find((item) => item.id === solicitud.etiqueta)?.nombre || dato(solicitud.etiqueta);
  const grupo = (solicitud.grupo || '').split(',').filter(Boolean).map((id) => GRUPOS.find((item) => item.id === id)?.nombre || id).join(', ');
  const personas = solicitud.personas.filter((persona) => persona.nombre.trim());
  const juridico = alcance === 'juridico';
  const marcarPredio = onMarca !== undefined && !juridico;
  if (alcance === 'tecnico') {
    const informe = solicitud.informe_visita;
    const datos = informe?.datos || {};
    const medicionTecnica = medicionInicial(datos);
    const propuesto = solicitud.poligono_solicitante || (solicitud.tiene_poligono ? { superficie_ha: String(solicitud.superficie_ha), vertices: solicitud.vertices || [] } : null);
    const visita = solicitud.poligono_visita || null;
    const diagnosticos = solicitud.diagnostico_visita || [];
    const mapaDe = (vertices: { lat: number; lng: number }[] | undefined) => (vertices || []).length >= 3 ? <MapaPoligono className="mapa" lectura vertices={vertices || []} municipio={solicitud.municipio} /> : <p className="nota">Sin polígono</p>;
    if (solicitud.programa === 'MFS') {
      return (
        <div className="review-grid">
          <article className="review-card" style={{ gridColumn: '1 / -1' }}>
            <div className="review-header"><h3>Polígono del estudio</h3></div>
            <div className="review-body">
              <p className="nota">Superficie del estudio: {propuesto?.superficie_ha ? `${propuesto.superficie_ha} ha` : 'Sin polígono'}. El área técnica revisa en gabinete la superficie arbolada, el área natural protegida y la sobreposición.</p>
              {mapaDe(propuesto?.vertices)}
            </div>
          </article>
        </div>
      );
    }
    return (
      <div className="review-grid">
        <article className="review-card">
          <div className="review-header"><h3>Polígono de la solicitud</h3></div>
          <div className="review-body">
            <p className="nota">Superficie propuesta: {propuesto?.superficie_ha ? `${propuesto.superficie_ha} ha` : 'Sin polígono'}.</p>
            {mapaDe(propuesto?.vertices)}
            {solicitud.tiene_poligono && !visita ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/shapefile`).catch(() => undefined)}>Descargar polígono de la solicitud</button> : null}
          </div>
        </article>
        <article className="review-card">
          <div className="review-header"><h3>Polígono de la visita</h3></div>
          <div className="review-body">
            <p className="nota">Superficie de la visita: {visita?.superficie_ha ? `${visita.superficie_ha} ha` : 'Sin polígono de visita'}.</p>
            {visita ? mapaDe(visita.vertices) : <p className="nota">Sin polígono de visita</p>}
            {visita ? <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/shapefile`).catch(() => undefined)}>Descargar polígono de la visita</button> : null}
          </div>
        </article>
        <article className="review-card" style={{ gridColumn: '1 / -1' }}>
          <div className="review-header"><h3>Datos de la visita</h3></div>
          <div className="review-body">
            <dl>
              <FilaLectura etiqueta="Superficie comprobada" valor={solicitud.validacion_superficie?.comprobada ? `${solicitud.validacion_superficie.comprobada} ha` : 'Sin comprobar'} />
              <FilaLectura etiqueta="Técnico" valor={informe?.tecnico || 'Sin registrar'} />
              <FilaLectura etiqueta="Fecha de la visita" valor={informe?.fecha_visita || 'Sin fecha'} />
              <FilaLectura etiqueta="Observaciones" valor={informe?.observaciones || 'Sin observaciones'} />
            </dl>
            <TablaParametros id={solicitud.id} programa={solicitud.programa} medicion={medicionTecnica} />
            <p className="nota">Diagnóstico de la delegación</p>
            {diagnosticos.length ? diagnosticos.map((archivo) => <button key={archivo.id} type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${archivo.id}`)}>{archivo.titulo || archivo.nombre}</button>) : <p className="nota">Sin diagnóstico</p>}
            <p className="nota">Minuta de la visita</p>
            {solicitud.minuta_visita ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${solicitud.minuta_visita?.id}`)}>Minuta de visita</button> : <p className="nota">Sin minuta</p>}
          </div>
        </article>
      </div>
    );
  }
  if (juridico) {
    const papeles = papelesJuridicos(solicitud);
    return (
      <div className="review-grid">
        <article className="review-card" style={{ gridColumn: '1 / -1' }}>
          <div className="review-header"><h3>Formatos y documentación legal</h3></div>
          <div className="review-body">
            {papeles.length === 0 ? <p className="helper">Esta solicitud no tiene la Solicitud Única, el registro de la persona ni documentación legal.</p> : (
              <ul className="lista-docs">
                {papeles.map((archivo) => {
                  const marca = marcas?.[archivo.id];
                  const juridica = (solicitud.revision_juridica || []).find((item) => item.archivo_id === archivo.id);
                  return (
                    <li key={archivo.id} className="doc-fila">
                      <p className="nombre-doc">{archivo.titulo || archivo.clase}</p>
                      <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${archivo.id}`)}>{archivo.nombre}</button>
                      {onMarca ? (
                        <>
                          <div className="doc-marca">
                            <button type="button" className={marca?.correcto === true ? 'marca ok' : 'marca'} onClick={() => onMarca(archivo.id, true)} aria-label="Válido">✓</button>
                            <button type="button" className={marca?.correcto === false ? 'marca no' : 'marca'} onClick={() => onMarca(archivo.id, false)} aria-label="No válido">✗</button>
                          </div>
                          <p className="nota">{marca?.correcto === true ? 'Válido' : marca?.correcto === false ? 'No válido' : 'En espera'}</p>
                          {marca?.correcto === false && onNota ? (
                            <label className="campo">Observaciones
                              <textarea value={marca?.nota || marca?.nota_subsanacion || ''} onChange={(evento) => onNota(archivo.id, evento.target.value)} />
                            </label>
                          ) : null}
                        </>
                      ) : juridica ? <p className="nota">{juridica.correcto ? 'Válido' : `No válido. ${juridica.nota}`}</p> : null}
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </article>
      </div>
    );
  }
  const mostrarSuperficie = Boolean(solicitud.fecha_visita);
  return (
    <div className="review-grid">
      {solicitud.comunicaciones_subsanacion?.length ? <details><summary>Historial de comunicaciones de subsanación</summary>{solicitud.comunicaciones_subsanacion.map((item, n) => <p key={n}>{item.titulo || 'Documento'}: {item.nota} {item.fecha || ''}</p>)}</details> : null}
      {mostrarSuperficie ? <ValidacionDeSuperficie key={solicitud.id} solicitud={solicitud} fechaCierre={convocatoria.vigencia_fin} onCambio={onCambio} /> : null}
      {solicitud.firma_codigo || (solicitud.formatos || []).length ? (
        <article className="review-card">
          <div className="review-header"><h3>Formatos de la solicitud</h3></div>
          <div className="review-body">
            {solicitud.firma_codigo ? <dl><FilaLectura etiqueta="Firma electrónica" valor={solicitud.firma_codigo} /></dl> : null}
            {solicitud.firma_codigo ? <p className="helper">Esta clave es la firma de quien solicita durante todo el trámite.</p> : null}
            <ul className="lista-docs">
              {(solicitud.formatos || []).map((archivo) => (
                <li key={archivo.id} className="doc-fila">
                  <p className="nombre-doc">{archivo.titulo || archivo.nombre}</p>
                  <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${archivo.id}`)}>{archivo.nombre}</button>
                </li>
              ))}
            </ul>
          </div>
        </article>
      ) : null}
      <article className="review-card">
        <div className="review-header"><h3>Programa y refrendos</h3></div>
        <div className="review-body"><dl>
          <FilaLectura etiqueta="Programa" valor={PROGRAMAS[solicitud.programa] || solicitud.programa} />
          <FilaLectura etiqueta="Convocatoria" valor={convocatoria.titulo} />
          <FilaLectura etiqueta="Estado" valor={etiquetaEstado(solicitud.estado)} />
          {dictamen ? <FilaLectura etiqueta="Folio" valor={solicitud.folio || 'Sin folio'} /> : (
            <>
              {solicitud.prefolio ? <FilaLectura etiqueta="Prefolio" valor={solicitud.prefolio} /> : null}
              {solicitud.folio ? <FilaLectura etiqueta="Folio" valor={solicitud.folio} /> : null}
            </>
          )}
          {solicitud.estado !== 'borrador' && solicitud.momento ? <FilaLectura etiqueta="Envío" valor={solicitud.momento} /> : null}
          <FilaLectura etiqueta="Folio de refrendo" valor={(solicitud.refrendos || []).map((item) => item.folio.trim()).filter(Boolean).join(', ') || 'No'} />
          {leerCuenta()?.puesto === 'comite' ? (solicitud.refrendos || []).map((item, indice) => <FilaLectura key={`${item.anio}-${indice}`} etiqueta={`Refrendo ${item.anio}`} valor={item.folio || 'Sin folio'} />) : null}
          <FilaLectura etiqueta="Documentación en PROBOSQUE" valor={solicitud.documentacion_en_probosque ? 'Sí, y no pasa de tres años' : 'No'} />
        </dl></div>
      </article>
      <article className="review-card">
        <div className="review-header"><h3>Solicitante</h3></div>
        <div className="review-body"><dl>
          <FilaLectura etiqueta="Etiqueta" valor={etiqueta} />
          <FilaLectura etiqueta="Grupo" valor={grupo} />
        </dl></div>
      </article>
      {personas.map((persona) => (
        <article key={persona.papel} className="review-card">
          <div className="review-header"><h3>{etiquetaPapel(persona.papel)}</h3></div>
          <div className="review-body"><dl>
            <FilaLectura etiqueta="Nombre" valor={dato([persona.nombre, persona.primer_apellido, persona.segundo_apellido].filter(Boolean).join(' '))} />
            {persona.papel === 'denominacion' ? null : <FilaLectura etiqueta="CURP" valor={dato(persona.curp)} />}
            {persona.papel === 'denominacion' ? null : <FilaLectura etiqueta="Domicilio" valor={dato([persona.calle, persona.colonia, persona.municipio_domicilio, persona.codigo_postal].filter(Boolean).join(', '))} />}
          </dl></div>
        </article>
      ))}
      <article className="review-card">
        <div className="review-header">
          <h3>Predio</h3>
          {marcarPredio ? (
            <div className="doc-marca">
              <button type="button" className={marcas?.[PREDIO_ID]?.correcto === true ? 'marca ok' : 'marca'} onClick={() => onMarca(PREDIO_ID, true)} aria-label="Predio correcto">✓</button>
              <button type="button" className={marcas?.[PREDIO_ID]?.correcto === false ? 'marca no' : 'marca'} onClick={() => onMarca(PREDIO_ID, false)} aria-label="Predio no correcto">✗</button>
            </div>
          ) : null}
        </div>
        <div className="review-body"><dl>
          <FilaLectura etiqueta="Nombre" valor={dato(solicitud.nombre_predio)} />
          <FilaLectura etiqueta="Municipio" valor={dato(solicitud.municipio)} />
          <FilaLectura etiqueta="Localidad" valor={dato(solicitud.localidad)} />
          <FilaLectura etiqueta="Superficie" valor={solicitud.tiene_poligono ? `${solicitud.superficie_ha} ha` : 'Sin polígono'} />
          <FilaLectura etiqueta="PMF vigente" valor={solicitud.programa_manejo ? 'Sí' : 'No'} />
          <FilaLectura etiqueta="Certificado" valor={solicitud.tiene_certificado || solicitud.tipo_certificado?.trim() ? (solicitud.tipo_certificado?.trim() ? `Sí. Tipo: ${solicitud.tipo_certificado.trim()}` : 'Sí') : 'No'} />
        </dl>
        {(solicitud.vertices || []).length >= 3 ? <MapaPoligono className="mapa" lectura vertices={solicitud.vertices || []} municipio={solicitud.municipio} /> : <MapaPoligono className="mapa" lectura vertices={[]} municipio={solicitud.municipio} />}
        {marcarPredio && marcas?.[PREDIO_ID]?.correcto === false && onNota ? (
          <label className="campo" style={{ marginTop: 12 }}>Observaciones
            <textarea value={marcas[PREDIO_ID]?.nota || marcas[PREDIO_ID]?.nota_subsanacion || ''} onChange={(evento) => onNota(PREDIO_ID, evento.target.value)} />
          </label>
        ) : null}
        {!onMarca ? (
          <>
            {(solicitud.revision_delegacion || []).filter((item) => item.archivo_id === PREDIO_ID).map((item) => (
              <p key="predio-delegacion" className="nota">{item.correcto ? '✓ Correcto en la delegación' : `✗ Delegación: ${item.nota}`}</p>
            ))}
            {(solicitud.revision_juridica || []).filter((item) => item.archivo_id === PREDIO_ID).map((item) => (
              <p key="predio-juridico" className="nota">{item.correcto ? '✓ Correcto en el dictamen jurídico' : `✗ Dictamen jurídico: ${item.nota}`}</p>
            ))}
          </>
        ) : null}
        {solicitud.tiene_poligono ? (
          <button type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/shapefile`).catch(() => undefined)}>Descargar shapefile</button>
        ) : null}
        </div>
      </article>
      <article className="review-card">
        <div className="review-header"><h3>Datos técnicos y documentos</h3></div>
        <div className="review-body">
          <dl>
            {lineasTecnicas(solicitud.programa, solicitud.datos_tecnicos || {}).map((fila) => (
              <FilaLectura key={fila.clave} etiqueta={fila.etiqueta} valor={fila.valor} larga />
            ))}
          </dl>
          {(TECNICOS[solicitud.programa] || []).length === 0 ? <p className="helper">Este programa no pide un archivo técnico al registrar.</p> : null}
          {archivosVisibles(solicitud).length === 0 ? <p className="helper">No hay archivos.</p> : (
            <ul className="lista-docs">
              {archivosVisibles(solicitud).map((archivo) => {
                const marca = marcas?.[archivo.id];
                const delegacion = (solicitud.revision_delegacion || []).find((item) => item.archivo_id === archivo.id);
                const juridica = (solicitud.revision_juridica || []).find((item) => item.archivo_id === archivo.id);
                const conMarca = onMarca !== undefined && (!juridico || CLASES_JURIDICAS.has(archivo.clase));
                return (
                  <li key={archivo.id} className="doc-fila">
                    <p className="nombre-doc">{archivo.titulo || archivo.clase}</p>
                    <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${archivo.id}`)}>{archivo.nombre}</button>
                    {conMarca ? (
                      <>
                        <div className="doc-marca">
                          <button type="button" className={marca?.correcto === true ? 'marca ok' : 'marca'} onClick={() => onMarca(archivo.id, true)} aria-label="Aprobado">✓</button>
                          <button type="button" className={marca?.correcto === false ? 'marca no' : 'marca'} onClick={() => onMarca(archivo.id, false)} aria-label="No aprobado">✗</button>
                        </div>
                        <p className="nota">{marca?.correcto === true ? 'Aprobado' : marca?.correcto === false ? 'No aprobado' : 'En espera'}</p>
                        {marca?.correcto === false && onNota ? (
                          <label className="campo">Observaciones
                            <textarea value={marca?.nota || marca?.nota_subsanacion || ''} onChange={(evento) => onNota(archivo.id, evento.target.value)} />
                          </label>
                        ) : null}
                      </>
                    ) : archivo.clase === 'fo_pb_505' ? (
                      <p className="nota">{marcaJuridica(solicitud.dictamen_juridico) || 'Sin dictamen jurídico'}</p>
                    ) : archivo.clase === 'dictamen_tecnico' ? (
                      <p className="nota">{solicitud.dictamen_tecnico === 'factible' ? 'Factible' : solicitud.dictamen_tecnico === 'no_factible' ? 'No factible' : 'Sin dictamen técnico'}</p>
                    ) : (
                      <>
                        {delegacion ? <p className="nota">{delegacion.correcto ? '✓ Aprobado en la delegación' : `✗ No aprobado en la delegación: ${delegacion.nota}`}</p> : null}
                        {juridica && juridica.archivo_id !== -1 ? <p className="nota">{juridica.correcto ? '✓ Aprobado en el dictamen jurídico' : `✗ No aprobado en el dictamen jurídico: ${juridica.nota}`}</p> : null}
                        {!delegacion && !juridica ? <p className="nota">En espera</p> : null}
                      </>
                    )}
                    {[delegacion, juridica].filter(Boolean).map((revision, indice) => revision ? <div key={indice}>
                      {(revision.borrador?.fecha || revision.fecha) ? <p className="nota">{indice === 0 && delegacion ? 'Delegación' : 'Unidad Jurídica'} · {revision.borrador?.usuario_nombre || revision.usuario_nombre || 'Responsable no disponible'} · {revision.borrador?.fecha || revision.fecha}</p> : null}
                      {revision.historial?.length ? <details><summary>Historial de revisión</summary>{revision.historial.map((item, n) => <p key={n}>{item.usuario_nombre || 'Responsable no disponible'} · {item.fecha || 'Fecha no disponible'} · {item.nota || 'Sin observación'}</p>)}</details> : null}
                    </div> : null)}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </article>
      {solicitud.folio ? (
        <article className="review-card">
          <div className="review-header"><h3>Recepción</h3></div>
          <div className="review-body"><dl>
            <FilaLectura etiqueta="Recibió" valor={dato(solicitud.quien_recibio)} />
            <FilaLectura etiqueta="Fecha" valor={fechaDe(solicitud.fecha_recepcion)} />
            <FilaLectura etiqueta="Visita" valor={`${dato(solicitud.lugar_visita)} · ${fechaDe(solicitud.fecha_visita)}`} />
            <Link to={`/tramite/solicitudes/${solicitud.id}/visita`}>Consultar visita técnica</Link>
            {leerCuenta()?.clase === 'personal' ? <Link to={`/tramite/solicitudes/${solicitud.id}/informe-visita`}>{solicitud.programa === 'MFS' ? 'Consultar revisión de gabinete' : 'Consultar informe de visita técnica'}</Link> : null}
            <FilaLectura etiqueta="Observaciones" valor={dato(solicitud.observaciones)} />
          </dl></div>
        </article>
      ) : null}
      {solicitud.dictamen_juridico ? (
        <article className="review-card">
          <div className="review-header"><h3>Dictamen jurídico</h3></div>
          <div className="review-body"><dl>
            <FilaLectura etiqueta="Marca" valor={marcaJuridica(solicitud.dictamen_juridico)} />
          </dl></div>
        </article>
      ) : null}
      {solicitud.dictamen_tecnico ? (
        <article className="review-card">
          <div className="review-header"><h3>Dictamen técnico</h3></div>
          <div className="review-body">
            <p className="nota">{solicitud.dictamen_tecnico === 'factible' ? 'Factible.' : 'No factible.'}</p>
            {solicitud.dictamen_superficie ? <dl>
              <FilaLectura etiqueta="Superficie técnicamente factible" valor={solicitud.dictamen_superficie.superficie_factible != null ? `${solicitud.dictamen_superficie.superficie_factible} ha` : 'No disponible'} />
              <FilaLectura etiqueta="Justificación de ajustes" valor={solicitud.dictamen_superficie.justificacion || 'Sin ajustes registrados'} />
              <FilaLectura etiqueta="Fundamentación" valor={solicitud.dictamen_superficie.fundamentacion || 'No disponible'} />
              <FilaLectura etiqueta="Excepciones" valor={solicitud.dictamen_superficie.excepciones || 'Sin excepciones registradas'} />
            </dl> : null}
            {solicitud.archivos.filter((archivo) => archivo.clase === 'dictamen_tecnico').map((archivo) => (
              <button key={archivo.id} type="button" className="btn btn-outline" style={{ marginTop: 12 }} onClick={() => abrirArchivo(`/api/tramite/v1/solicitudes/${solicitud.id}/archivos/${archivo.id}`)}>{archivo.nombre}</button>
            ))}
          </div>
        </article>
      ) : null}
      <article className="review-card">
        <div className="review-header"><h3>Declaraciones</h3></div>
        <div className="review-body"><dl>
          <FilaLectura etiqueta="Sin litigio" valor={solicitud.declaratoria_sin_litigio ? 'Aceptada' : 'No'} />
          <FilaLectura etiqueta="Aviso de privacidad" valor={solicitud.aviso_privacidad ? 'Aceptado' : 'No'} />
        </dl></div>
      </article>
    </div>
  );
}

async function subirArchivos(solicitud: Solicitud, archivos: Record<string, File | null>) {
  let actual = solicitud;
  const entradas = Object.entries(archivos).filter((entrada): entrada is [string, File] => entrada[1] instanceof File);
  for (const [clave, archivo] of entradas) {
    const datos = new FormData();
    datos.set('archivo', archivo);
    if (clave.startsWith('pedido:')) {
      datos.set('clase', 'pedido');
      datos.set('nombre', clave.slice('pedido:'.length));
    } else if (clave.includes(':')) {
      const [clase, papel] = clave.split(':');
      const persona = actual.personas.find((item) => item.papel === papel);
      if (!persona?.id) continue;
      datos.set('clase', clase);
      datos.set('nombre', persona?.nombre || clase);
      datos.set('persona_id', String(persona?.id || 0));
    } else {
      datos.set('clase', clave);
      datos.set('nombre', archivo.name);
    }
    actual = await apiTramite<Solicitud>(`/solicitudes/${actual.id}/archivos`, { method: 'POST', body: datos });
  }
  return actual;
}
