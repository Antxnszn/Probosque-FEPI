import { useState } from 'react';
import { TablaEspecies, esEntero, filasDesdeTexto, filasEspecie, inventarioLimpio, type FilaEspecie } from './especiesVisita';
import { MapaRestauracion } from './MapaRestauracion';
import { cabeEnPredio, hectareasDe, leerAnillo, leerAnillos, type Vertice } from './restauracionGeometria';
import { lineasPlantaRestauracion, mensajePlantaRestauracion } from './restauracionPlanta';
import { lecturaVolumenPsa, mensajeVisitaPsahem } from './psaVolumen';

function numero(valor: string | undefined) {
  const limpio = (valor || '').trim().replace(',', '.');
  if (!limpio) return null;
  const n = Number(limpio);
  return Number.isFinite(n) ? n : null;
}

function declarado(datos: Record<string, string>, clave: string) {
  return numero(datos[clave]);
}

function suma(datos: Record<string, string>, claves: string[]) {
  return claves.reduce((total, clave) => total + (declarado(datos, clave) || 0), 0);
}

function alguno(datos: Record<string, string>, claves: string[]) {
  return claves.some((clave) => (declarado(datos, clave) || 0) > 0);
}

function hectarea(valor: number | null) {
  if (valor == null) return 'Sin registrar';
  return `${valor} ha`;
}

type Tramo = { concepto?: string; zona?: string; densidad?: string; edad?: string; cobertura?: string; sobrevivencia?: string };

const CONCEPTOS_CARBONO = [
  { clave: 'maderable', nombre: 'Plantación maderable', campo: 'maderable' },
  { clave: 'navideno', nombre: 'Plantación navideña', campo: 'navideno' },
  { clave: 'reforestacion', nombre: 'Reforestación', campo: 'reforestacion' },
];
const ZONAS_CARBONO = [
  { valor: 'templada', nombre: 'Templada' },
  { valor: 'semiarida', nombre: 'Semiárida' },
  { valor: 'tropical', nombre: 'Bosque tropical caducifolio' },
];
const FORMACIONES = [
  { valor: 'templado', nombre: 'Bosque templado' },
  { valor: 'tropical', nombre: 'Bosque tropical caducifolio' },
  { valor: 'semiarida', nombre: 'Vegetación semiárida' },
];
const ZONAS_CLIMA = [{ valor: 'templada', nombre: 'Templada' }, { valor: 'calida', nombre: 'Cálida' }];
const ANIOS = ['2023', '2024', '2025'];

function conceptosDeclarados(datos: Record<string, string>) {
  return CONCEPTOS_CARBONO.filter((concepto) => (declarado(datos, concepto.campo) || 0) > 0);
}

function zonasDelConcepto(medicion: Record<string, string>, concepto: string) {
  const clave = `tramo_${concepto}_zonas`;
  if (clave in medicion) return medicion[clave].split(',').map((zona) => zona.trim()).filter((zona) => ZONAS_CARBONO.some((item) => item.valor === zona));
  const legado = medicion.zona_forestal;
  return ZONAS_CARBONO.some((zona) => zona.valor === legado) ? [legado] : [];
}

function aniosDeclarados(datos: Record<string, string>, prefijo: 'preservacion' | 'mantenimiento') {
  return ANIOS.filter((anio) => (declarado(datos, `${prefijo}_${anio}`) || 0) > 0);
}

function formacionesDe(medicion: Record<string, string>) {
  if ('psa_formaciones' in medicion) return medicion.psa_formaciones.split(',').map((valor) => valor.trim()).filter((valor) => FORMACIONES.some((item) => item.valor === valor));
  return FORMACIONES.some((item) => item.valor === medicion.zona_forestal) ? [medicion.zona_forestal] : [];
}

function coberturaFormacion(medicion: Record<string, string>, formacion: string) {
  const clave = `psa_${formacion}_cobertura`;
  if (clave in medicion) return medicion[clave] || '';
  return medicion.zona_forestal === formacion ? medicion.cobertura_forestal || '' : '';
}

function zonaPreservacion(medicion: Record<string, string>, anio: string) {
  return medicion[`rhf_${anio}_zona`] || '';
}

function sobrevivenciaAnio(medicion: Record<string, string>, prefijo: 'rhf' | 'ps', anio: string) {
  const clave = `${prefijo}_${anio}_sobrevivencia`;
  if (clave in medicion) return medicion[clave] || '';
  return medicion.sobrevivencia || '';
}

function medidaTramo(medicion: Record<string, string>, concepto: string, zona: string, campo: 'densidad' | 'edad' | 'cobertura') {
  const clave = `tramo_${concepto}_${zona}_${campo}`;
  if (clave in medicion) return medicion[clave] || '';
  if (medicion.zona_forestal !== zona) return '';
  if (campo === 'densidad') return medicion.densidad || '';
  if (campo === 'edad') return medicion.edad || '';
  return concepto === 'reforestacion' ? medicion.cobertura_natural || '' : medicion.cobertura_comercial || '';
}

export function medicionInicial(datos: Record<string, string | string[] | Tramo[]> | undefined): Record<string, string> {
  const plano: Record<string, string> = {};
  Object.entries(datos || {}).forEach(([clave, valor]) => {
    if (clave === 'tramos' && Array.isArray(valor)) {
      const porConcepto: Record<string, string[]> = {};
      const formaciones: string[] = [];
      valor.forEach((parte) => {
        if (!parte || typeof parte !== 'object' || Array.isArray(parte)) return;
        const tramo = parte as Tramo;
        const concepto = tramo.concepto || '';
        const zona = tramo.zona || '';
        if (FORMACIONES.some((item) => item.valor === concepto)) {
          formaciones.push(concepto);
          if (tramo.cobertura != null && String(tramo.cobertura).trim()) plano[`psa_${concepto}_cobertura`] = String(tramo.cobertura);
          return;
        }
        const preservacion = concepto.match(/^preservacion_(2023|2024|2025)$/);
        if (preservacion) {
          if (ZONAS_CLIMA.some((item) => item.valor === zona)) plano[`rhf_${preservacion[1]}_zona`] = zona;
          if (tramo.sobrevivencia != null && String(tramo.sobrevivencia).trim()) plano[`rhf_${preservacion[1]}_sobrevivencia`] = String(tramo.sobrevivencia);
          return;
        }
        const mantenimiento = concepto.match(/^mantenimiento_(2023|2024|2025)$/);
        if (mantenimiento) {
          if (tramo.sobrevivencia != null && String(tramo.sobrevivencia).trim()) plano[`ps_${mantenimiento[1]}_sobrevivencia`] = String(tramo.sobrevivencia);
          return;
        }
        if (!CONCEPTOS_CARBONO.some((item) => item.clave === concepto) || !ZONAS_CARBONO.some((item) => item.valor === zona)) return;
        porConcepto[concepto] = [...(porConcepto[concepto] || []), zona];
        (['densidad', 'edad', 'cobertura'] as const).forEach((campo) => {
          if (tramo[campo] != null && String(tramo[campo]).trim()) plano[`tramo_${concepto}_${zona}_${campo}`] = String(tramo[campo]);
        });
      });
      if (formaciones.length) plano.psa_formaciones = formaciones.join(',');
      Object.entries(porConcepto).forEach(([concepto, zonas]) => { plano[`tramo_${concepto}_zonas`] = zonas.join(','); });
      return;
    }
    if (clave === 'poligonos' && Array.isArray(valor)) {
      valor.forEach((parte, indice) => { plano[`poligono_${indice + 1}`] = String(parte); });
      return;
    }
    if (clave === 'inventario' && Array.isArray(valor)) {
      plano.inventario = JSON.stringify(valor);
      return;
    }
    if (clave === 'dibujo_poligonos' || clave === 'dibujo_activo') {
      plano[clave] = typeof valor === 'string' ? valor : JSON.stringify(valor);
      return;
    }
    if (!Array.isArray(valor)) plano[clave] = String(valor);
  });
  const dibujo = leerAnillos(plano.dibujo_poligonos);
  if (dibujo.length) {
    Object.keys(plano).filter((clave) => /^poligono_\d+$/.test(clave)).forEach((clave) => { delete plano[clave]; });
    dibujo.forEach((anillo, indice) => {
      const hectareas = hectareasDe(anillo);
      if (hectareas != null) plano[`poligono_${indice + 1}`] = String(hectareas);
    });
  }
  return plano;
}

function inventarioDe(texto: string, modo: 'carbono' | 'plantas'): FilaEspecie[] {
  if (!texto.trim()) return [];
  try {
    return inventarioLimpio(filasEspecie(JSON.parse(texto), modo), modo);
  } catch {
    return [];
  }
}

export function datosInforme(programa: string, medicion: Record<string, string>, tecnicos: Record<string, string>): Record<string, string | string[] | Tramo[] | FilaEspecie[] | Vertice[] | Vertice[][]> {
  const claves: Record<string, string[]> = {
    CC: ['incendio', 'compensacion_carbono', 'sitios'],
    PSA: ['cuenca_alta', 'cuenca_media', 'tala', 'plagas', 'incendio', 'cambio_suelo', 'clase_agua', 'lluvia', 'infiltracion', 'pendiente'],
    RHF: ['cobertura_copa', 'cambio_suelo', 'tipo_vegetacion', 'zona_climatica', 'plantas_vistas', 'obras_suelo'],
    PS: ['numero_poligonos', 'preparacion_terreno', 'area_natural', 'pinus_patula', 'comercializacion', 'siniestro', 'especies'],
  };
  const salida: Record<string, string | string[] | Tramo[] | FilaEspecie[] | Vertice[] | Vertice[][]> = {};
  (claves[programa] || []).forEach((clave) => {
    const valor = (medicion[clave] || '').trim();
    if (valor) salida[clave] = valor;
  });
  if (programa === 'CC') {
    const tramos: Tramo[] = [];
    conceptosDeclarados(tecnicos).forEach((concepto) => {
      zonasDelConcepto(medicion, concepto.clave).forEach((zona) => {
        const tramo: Tramo = { concepto: concepto.clave, zona };
        (['densidad', 'edad', 'cobertura'] as const).forEach((campo) => {
          const valor = medidaTramo(medicion, concepto.clave, zona, campo).trim();
          if (valor) tramo[campo] = valor;
        });
        tramos.push(tramo);
      });
    });
    if (tramos.length) salida.tramos = tramos;
    const inventario = inventarioDe(medicion.inventario || '', 'carbono');
    if (inventario.length) salida.inventario = inventario;
  }
  if (programa === 'PSA') {
    const tramos: Tramo[] = formacionesDe(medicion).map((formacion) => {
      const tramo: Tramo = { concepto: formacion };
      const cobertura = coberturaFormacion(medicion, formacion).trim();
      if (cobertura) tramo.cobertura = cobertura;
      return tramo;
    });
    if (tramos.length) salida.tramos = tramos;
  }
  if (programa === 'RHF') {
    const tramos: Tramo[] = aniosDeclarados(tecnicos, 'preservacion').map((anio) => {
      const tramo: Tramo = { concepto: `preservacion_${anio}` };
      const zona = zonaPreservacion(medicion, anio);
      const sobrevivencia = sobrevivenciaAnio(medicion, 'rhf', anio).trim();
      if (zona) tramo.zona = zona;
      if (sobrevivencia) tramo.sobrevivencia = sobrevivencia;
      return tramo;
    });
    if (tramos.length) salida.tramos = tramos;
  }
  if (programa === 'PS') {
    const tramos: Tramo[] = aniosDeclarados(tecnicos, 'mantenimiento').map((anio) => {
      const tramo: Tramo = { concepto: `mantenimiento_${anio}` };
      const sobrevivencia = sobrevivenciaAnio(medicion, 'ps', anio).trim();
      if (sobrevivencia) tramo.sobrevivencia = sobrevivencia;
      return tramo;
    });
    if (tramos.length) salida.tramos = tramos;
    const inventario = inventarioDe(medicion.inventario || '', 'plantas');
    if (inventario.length) salida.inventario = inventario;
  }
  if (programa === 'RHF' && !alguno(tecnicos, ['preservacion_2023', 'preservacion_2024', 'preservacion_2025'])) delete salida.sobrevivencia;
  if (programa === 'PS' && !alguno(tecnicos, ['mantenimiento_2023', 'mantenimiento_2024', 'mantenimiento_2025'])) delete salida.sobrevivencia;
  if (programa === 'RHF') {
    const dibujo = leerAnillos(medicion.dibujo_poligonos);
    const activo = leerAnillo(medicion.dibujo_activo);
    if (dibujo.length) {
      salida.dibujo_poligonos = dibujo;
      salida.poligonos = dibujo.map((anillo) => String(hectareasDe(anillo) ?? 0));
    } else {
      const poligonos = Object.keys(medicion).filter((clave) => /^poligono_\d+$/.test(clave)).sort((a, b) => Number(a.split('_')[1]) - Number(b.split('_')[1])).map((clave) => medicion[clave].trim()).filter(Boolean);
      if (poligonos.length) salida.poligonos = poligonos;
    }
    if (activo.length) salida.dibujo_activo = activo;
  }
  return salida;
}

function textoHa(datos: Record<string, string>, clave: string) {
  const valor = declarado(datos, clave);
  return valor == null ? '0 ha' : `${valor} ha`;
}

export function HectareasSolicitud({ programa, datos, tipo, geografica }: { programa: string; datos: Record<string, string>; tipo: string; geografica: string | null }) {
  const tiposPersona: Record<string, string> = { persona_fisica: 'Persona física', persona_juridica: 'Persona jurídica', nucleo_agrario: 'Núcleo agrario' };
  const filas: { etiqueta: string; valor: string }[] = programa === 'CC' ? [
    { etiqueta: 'Superficie declarada', valor: textoHa(datos, 'superficie_total') },
    { etiqueta: 'Plantación maderable', valor: textoHa(datos, 'maderable') },
    { etiqueta: 'Plantación navideña', valor: textoHa(datos, 'navideno') },
    { etiqueta: 'Reforestación', valor: textoHa(datos, 'reforestacion') },
    { etiqueta: 'Superficie del polígono', valor: geografica ? `${geografica} ha` : 'Sin polígono' },
  ] : programa === 'PSA' ? [
    { etiqueta: 'Superficie estatal', valor: textoHa(datos, 'superficie_estatal') },
    { etiqueta: 'Superficie del polígono', valor: geografica ? `${geografica} ha` : 'Sin polígono' },
    { etiqueta: 'Año de convenio CONAFOR', valor: (datos.anio_convenio || '').trim() || 'Sin convenio' },
    { etiqueta: 'Superficie CONAFOR', valor: textoHa(datos, 'superficie_conafor') },
  ] : programa === 'RHF' ? [
    { etiqueta: 'Superficie total', valor: textoHa(datos, 'superficie_total') },
    { etiqueta: 'Modalidad uno', valor: textoHa(datos, 'modalidad_uno') },
    { etiqueta: 'Modalidad dos', valor: textoHa(datos, 'modalidad_dos') },
    { etiqueta: 'Bosques de agua', valor: textoHa(datos, 'bosques_agua') },
    { etiqueta: 'Preservación 2023', valor: textoHa(datos, 'preservacion_2023') },
    { etiqueta: 'Preservación 2024', valor: textoHa(datos, 'preservacion_2024') },
    { etiqueta: 'Preservación 2025', valor: textoHa(datos, 'preservacion_2025') },
  ] : programa === 'PS' ? [
    { etiqueta: 'Concepto I', valor: hectarea((declarado(datos, 'comercial') || 0) > 0 ? declarado(datos, 'comercial') : suma(datos, ['maderable', 'navideno', 'agave', 'celulosico', 'dendroenergeticos', 'follaje', 'biocombustible', 'agroforestal', 'otros'])) },
    { etiqueta: 'Mantenimiento 2023', valor: textoHa(datos, 'mantenimiento_2023') },
    { etiqueta: 'Mantenimiento 2024', valor: textoHa(datos, 'mantenimiento_2024') },
    { etiqueta: 'Mantenimiento 2025', valor: textoHa(datos, 'mantenimiento_2025') },
    { etiqueta: 'Navideña', valor: textoHa(datos, 'superficie_navidad') },
    { etiqueta: 'Año de establecimiento navideño', valor: (datos.anio_establecimiento || '').trim() || 'Sin año' },
    { etiqueta: 'Tipo de persona', valor: tiposPersona[tipo] || 'Sin tipo' },
    { etiqueta: 'Otro programa con el mismo propósito', valor: datos.otro_programa === 'si' ? 'Sí' : 'No' },
  ] : [];
  if (!filas.length) return null;
  return (
    <div>
      <div className="part-heading"><strong>Hectáreas de la solicitud</strong></div>
      <p className="nota">Vienen de la solicitud de esta convocatoria. La visita las muestra y no las vuelve a capturar.</p>
      <dl className="validacion-resumen">
        {filas.map((item) => <div className="review-row" key={item.etiqueta}><dt>{item.etiqueta}</dt><dd>{item.valor}</dd></div>)}
      </dl>
    </div>
  );
}

function Lista({ etiqueta, valor, opciones, onChange }: { etiqueta: string; valor: string; opciones: { valor: string; nombre: string }[]; onChange: (valor: string) => void }) {
  const extras = valor && !opciones.some((opcion) => opcion.valor === valor) ? [{ valor, nombre: valor }] : [];
  return (
    <label className="campo">{etiqueta}
      <select value={valor} onChange={(evento) => onChange(evento.target.value)}>
        <option value="">Sin registrar</option>
        {[...opciones, ...extras].map((opcion) => <option key={opcion.valor} value={opcion.valor}>{opcion.nombre}</option>)}
      </select>
    </label>
  );
}

function Numero({ etiqueta, valor, onChange, entero }: { etiqueta: string; valor: string; onChange: (valor: string) => void; entero?: boolean }) {
  return <label className="campo">{etiqueta}<input type="number" min="0" step={entero ? '1' : 'any'} inputMode={entero ? 'numeric' : 'decimal'} value={valor} onChange={(evento) => { if (!entero || esEntero(evento.target.value)) onChange(evento.target.value); }} /></label>;
}

const SI_NO = [{ valor: 'no', nombre: 'No' }, { valor: 'si', nombre: 'Sí' }];

function medicionConDibujo(medicion: Record<string, string>, cerrados: Vertice[][], activo: Vertice[]) {
  const siguiente: Record<string, string> = {};
  Object.entries(medicion).forEach(([clave, valor]) => {
    if (!/^poligono_\d+$/.test(clave) && clave !== 'dibujo_poligonos' && clave !== 'dibujo_activo') siguiente[clave] = valor;
  });
  if (cerrados.length) siguiente.dibujo_poligonos = JSON.stringify(cerrados);
  if (activo.length) siguiente.dibujo_activo = JSON.stringify(activo);
  cerrados.forEach((anillo, indice) => {
    const hectareas = hectareasDe(anillo);
    if (hectareas != null) siguiente[`poligono_${indice + 1}`] = String(hectareas);
  });
  return siguiente;
}

export function MedicionCampos({ programa, medicion, datosTecnicos, limite = [], municipio = '', onChange }: { programa: string; medicion: Record<string, string>; datosTecnicos: Record<string, string>; limite?: Vertice[]; municipio?: string; onChange: (medicion: Record<string, string>) => void }) {
  const [avisoDibujo, setAvisoDibujo] = useState('');
  const cerrados = leerAnillos(medicion.dibujo_poligonos);
  const activo = leerAnillo(medicion.dibujo_activo);
  const navidad = (declarado(datosTecnicos, 'superficie_navidad') || 0) > 0;
  const conceptoI = (declarado(datosTecnicos, 'comercial') || 0) > 0 || suma(datosTecnicos, ['maderable', 'navideno', 'agave', 'celulosico', 'dendroenergeticos', 'follaje', 'biocombustible', 'agroforestal', 'otros']) > 0;
  function poner(clave: string, valor: string) {
    onChange({ ...medicion, [clave]: valor });
  }
  function publicar(siguientes: Vertice[][], abierto: Vertice[]) {
    onChange(medicionConDibujo(medicion, siguientes, abierto));
  }
  function puntoRestauracion(punto: Vertice) {
    if (limite.length < 3) {
      setAvisoDibujo('La solicitud no tiene polígono.');
      return;
    }
    const prueba = [...activo, punto];
    if (!cabeEnPredio(limite, prueba)) {
      setAvisoDibujo('Ese punto queda fuera del polígono de la solicitud.');
      return;
    }
    setAvisoDibujo('');
    publicar(cerrados, prueba);
  }
  function cerrarPoligono() {
    if (activo.length < 3) {
      setAvisoDibujo('El polígono necesita al menos tres puntos.');
      return;
    }
    if (!cabeEnPredio(limite, activo)) {
      setAvisoDibujo('Ese polígono queda fuera del polígono de la solicitud.');
      return;
    }
    setAvisoDibujo('');
    publicar([...cerrados, activo], []);
  }
  function quitarPunto() {
    setAvisoDibujo('');
    publicar(cerrados, activo.slice(0, -1));
  }
  function quitarPoligono() {
    setAvisoDibujo('');
    if (activo.length) {
      publicar(cerrados, []);
      return;
    }
    publicar(cerrados.slice(0, -1), []);
  }
  const volumenPsa = programa === 'PSA' ? lecturaVolumenPsa(datosTecnicos.superficie_estatal, medicion) : null;
  const avisoPsa = programa === 'PSA' ? mensajeVisitaPsahem(medicion) : '';
  return (
    <div className="medicion">
      {programa === 'CC' ? <>
        {conceptosDeclarados(datosTecnicos).map((concepto) => {
          const zonas = zonasDelConcepto(medicion, concepto.clave);
          const hectareas = declarado(datosTecnicos, concepto.campo);
          return (
            <section className="tramo" key={concepto.clave}>
              <h3>{concepto.nombre} ({hectareas} ha)</h3>
              <div className="tramo-zonas">
                {ZONAS_CARBONO.map((zona) => (
                  <label className="declaration-line" key={zona.valor}>
                    <input type="checkbox" checked={zonas.includes(zona.valor)} onChange={() => {
                      const siguiente = zonas.includes(zona.valor) ? zonas.filter((valor) => valor !== zona.valor) : [...zonas, zona.valor];
                      poner(`tramo_${concepto.clave}_zonas`, ZONAS_CARBONO.map((item) => item.valor).filter((valor) => siguiente.includes(valor)).join(','));
                    }} />
                    {zona.nombre}
                  </label>
                ))}
              </div>
              {zonas.map((zona) => (
                <div className="tramo-zona" key={zona}>
                  <strong>{ZONAS_CARBONO.find((item) => item.valor === zona)?.nombre}</strong>
                  <Numero etiqueta="Densidad (%)" valor={medidaTramo(medicion, concepto.clave, zona, 'densidad')} onChange={(valor) => poner(`tramo_${concepto.clave}_${zona}_densidad`, valor)} />
                  <Numero etiqueta="Edad (años)" valor={medidaTramo(medicion, concepto.clave, zona, 'edad')} onChange={(valor) => poner(`tramo_${concepto.clave}_${zona}_edad`, valor)} />
                  <Numero etiqueta="Cobertura de bosque natural (%)" valor={medidaTramo(medicion, concepto.clave, zona, 'cobertura')} onChange={(valor) => poner(`tramo_${concepto.clave}_${zona}_cobertura`, valor)} />
                </div>
              ))}
            </section>
          );
        })}
        <Lista etiqueta="Incendio esta temporada o la anterior" valor={medicion.incendio || ''} opciones={SI_NO} onChange={(valor) => poner('incendio', valor)} />
        <Lista etiqueta="Otro pago por captura de carbono" valor={medicion.compensacion_carbono || ''} opciones={SI_NO} onChange={(valor) => poner('compensacion_carbono', valor)} />
        <Numero etiqueta="Sitios medidos" valor={medicion.sitios || ''} entero onChange={(valor) => poner('sitios', valor)} />
        <TablaEspecies modo="carbono" filas={filasDesdeTexto(medicion.inventario, 'carbono')} onChange={(filas) => poner('inventario', JSON.stringify(filas))} />
        <p className="nota" style={{ gridColumn: '1 / -1' }}>Cada fila es una especie del predio. Esas filas, los sitios y la superficie alimentan las toneladas. La tonelada no se escribe aquí.</p>
      </> : null}
      {programa === 'PSA' ? <>
        <section className="tramo">
          <h3>Formación forestal</h3>
          <div className="tramo-zonas">
            {FORMACIONES.map((formacion) => {
              const marcadas = formacionesDe(medicion);
              return (
                <label className="declaration-line" key={formacion.valor}>
                  <input type="checkbox" checked={marcadas.includes(formacion.valor)} onChange={() => {
                    const siguiente = marcadas.includes(formacion.valor) ? marcadas.filter((valor) => valor !== formacion.valor) : [...marcadas, formacion.valor];
                    poner('psa_formaciones', FORMACIONES.map((item) => item.valor).filter((valor) => siguiente.includes(valor)).join(','));
                  }} />
                  {formacion.nombre}
                </label>
              );
            })}
          </div>
          {formacionesDe(medicion).map((formacion) => (
            <div className="tramo-zona" key={formacion}>
              <strong>{FORMACIONES.find((item) => item.valor === formacion)?.nombre}</strong>
              <Numero etiqueta="Cobertura arbolada (%)" valor={coberturaFormacion(medicion, formacion)} onChange={(valor) => poner(`psa_${formacion}_cobertura`, valor)} />
            </div>
          ))}
        </section>
        <Numero etiqueta="Superficie en cuenca alta (%)" valor={medicion.cuenca_alta || ''} onChange={(valor) => poner('cuenca_alta', valor)} />
        <Numero etiqueta="Superficie en cuenca media o baja (%)" valor={medicion.cuenca_media || ''} onChange={(valor) => poner('cuenca_media', valor)} />
        <Lista etiqueta="Tala clandestina" valor={medicion.tala || ''} opciones={SI_NO} onChange={(valor) => poner('tala', valor)} />
        <Lista etiqueta="Plagas o enfermedades" valor={medicion.plagas || ''} opciones={SI_NO} onChange={(valor) => poner('plagas', valor)} />
        <Lista etiqueta="Incendio esta temporada o la anterior" valor={medicion.incendio || ''} opciones={SI_NO} onChange={(valor) => poner('incendio', valor)} />
        <Lista etiqueta="Cambio de uso de suelo forestal" valor={medicion.cambio_suelo || ''} opciones={SI_NO} onChange={(valor) => poner('cambio_suelo', valor)} />
        <Lista etiqueta="Corriente o cuerpo de agua" valor={medicion.clase_agua || ''} opciones={[{ valor: 'permanente', nombre: 'Río o arroyo permanente' }, { valor: 'intermitente', nombre: 'Presa, lago, laguna, bordo o corriente intermitente' }, { valor: 'ninguno', nombre: 'Ninguno' }]} onChange={(valor) => poner('clase_agua', valor)} />
        <Numero etiqueta="Lluvia del periodo (mm)" valor={medicion.lluvia || ''} onChange={(valor) => poner('lluvia', valor)} />
        <Numero etiqueta="Infiltración del suelo (mm/h)" valor={medicion.infiltracion || ''} onChange={(valor) => poner('infiltracion', valor)} />
        <Numero etiqueta="Pendiente (%)" valor={medicion.pendiente || ''} onChange={(valor) => poner('pendiente', valor)} />
        <p className="nota" style={{ gridColumn: '1 / -1' }}>La lluvia, la infiltración y la pendiente, con la cuenca alta y las hectáreas de la solicitud, alimentan el volumen. El metro cúbico no se escribe. Es una estimación: la Gaceta no publica esta cuenta.</p>
        <label className="campo">Hectáreas de cuenca alta<input value={volumenPsa?.hectareas || 'Sin cálculo'} readOnly /></label>
        <label className="campo">Lámina estimada<input value={volumenPsa?.lamina || 'Sin cálculo'} readOnly /></label>
        <label className="campo">Volumen potencial infiltrado<input value={volumenPsa?.volumen || 'Sin cálculo'} readOnly /></label>
        {avisoPsa ? <p className="aviso" style={{ gridColumn: '1 / -1' }}>{avisoPsa}</p> : null}
      </> : null}
      {programa === 'RHF' ? <>
        <Numero etiqueta="Cobertura arbórea (%)" valor={medicion.cobertura_copa || ''} onChange={(valor) => poner('cobertura_copa', valor)} />
        <Lista etiqueta="Cambio de uso de suelo forestal" valor={medicion.cambio_suelo || ''} opciones={SI_NO} onChange={(valor) => poner('cambio_suelo', valor)} />
        <Lista etiqueta="Tipo de vegetación" valor={medicion.tipo_vegetacion || ''} opciones={[{ valor: 'Bosque templado', nombre: 'Bosque templado' }, { valor: 'Bosque tropical', nombre: 'Bosque tropical' }, { valor: 'Otra vegetación forestal', nombre: 'Otra vegetación forestal' }]} onChange={(valor) => poner('tipo_vegetacion', valor)} />
        {alguno(datosTecnicos, ['modalidad_dos', 'bosques_agua']) ? <Lista etiqueta="Zona climática del predio" valor={medicion.zona_climatica || ''} opciones={ZONAS_CLIMA} onChange={(valor) => poner('zona_climatica', valor)} /> : null}
        <div className="mapa-restauracion">
          <p className="nota">El contorno verde es el polígono de la solicitud. Con tres puntos, el primero se pone verde: tócalo para cerrar ese pedazo y empezar el siguiente. Las hectáreas salen del dibujo.</p>
          {limite.length >= 3 ? <MapaRestauracion limite={limite} cerrados={cerrados} activo={activo} municipio={municipio} onPunto={puntoRestauracion} onCerrar={cerrarPoligono} /> : <p className="aviso">La solicitud no tiene polígono.</p>}
          <div className="mapa-acciones">
            <button type="button" className="btn btn-outline" onClick={cerrarPoligono}>Cerrar polígono</button>
            <button type="button" className="btn btn-outline" onClick={quitarPunto}>Quitar último punto</button>
            <button type="button" className="btn btn-outline" onClick={quitarPoligono}>Quitar polígono</button>
          </div>
          <p className="poligonos-ha">{cerrados.length ? cerrados.map((anillo, indice) => <span key={indice}>{`Polígono ${indice + 1}: ${hectareasDe(anillo) ?? 0} ha`}</span>) : 'Todavía no hay un polígono cerrado.'}{activo.length >= 3 ? <span>Toca el punto verde para cerrar este polígono.</span> : null}</p>
          {avisoDibujo ? <p className="aviso">{avisoDibujo}</p> : null}
        </div>
        {aniosDeclarados(datosTecnicos, 'preservacion').map((anio) => (
          <section className="tramo" key={anio}>
            <h3>Preservación {anio} ({declarado(datosTecnicos, `preservacion_${anio}`)} ha)</h3>
            <Lista etiqueta="Zona climática" valor={zonaPreservacion(medicion, anio)} opciones={ZONAS_CLIMA} onChange={(valor) => poner(`rhf_${anio}_zona`, valor)} />
            <Numero etiqueta="Sobrevivencia (%)" valor={sobrevivenciaAnio(medicion, 'rhf', anio)} onChange={(valor) => poner(`rhf_${anio}_sobrevivencia`, valor)} />
          </section>
        ))}
        {alguno(datosTecnicos, ['modalidad_dos', 'bosques_agua', 'preservacion_2023', 'preservacion_2024', 'preservacion_2025']) ? (
          <section className="tramo">
            <h3>Planta que propone el diagnóstico</h3>
            <p className="nota">No se captura a ojo. En zona templada, de 0 a 30 % son 600 a 800 plantas por hectárea y de 31 a 49 % son 250 a 400. El sistema deja el rango. La modalidad uno no lleva planta. En zona cálida la Gaceta no separa mínimo y máximo, así que no hay rango. Este dato queda para el vale; no sustituye a las plantas vistas.</p>
            {lineasPlantaRestauracion(datosTecnicos, medicion).map((linea) => (
              <label className="campo" key={linea.etiqueta}>{linea.etiqueta}<input value={linea.valor} readOnly /></label>
            ))}
            {mensajePlantaRestauracion(datosTecnicos, medicion) ? <p className="aviso">{mensajePlantaRestauracion(datosTecnicos, medicion)}</p> : null}
          </section>
        ) : null}
        <Numero etiqueta="Plantas vistas" valor={medicion.plantas_vistas || ''} entero onChange={(valor) => poner('plantas_vistas', valor)} />
        <Numero etiqueta="Obras de suelo vistas" valor={medicion.obras_suelo || ''} entero onChange={(valor) => poner('obras_suelo', valor)} />
        <p className="nota" style={{ gridColumn: '1 / -1' }}>El número de plantas y de obras vistas queda en esta medición. No es un umbral de la convocatoria.</p>
      </> : null}
      {programa === 'PS' ? <>
        {conceptoI ? <>
          <Numero etiqueta="Polígonos del concepto I" valor={medicion.numero_poligonos || ''} entero onChange={(valor) => poner('numero_poligonos', valor)} />
          <Lista etiqueta="Preparación del terreno antes de plantar" valor={medicion.preparacion_terreno || ''} opciones={SI_NO} onChange={(valor) => poner('preparacion_terreno', valor)} />
          <Lista etiqueta="ANP federal" valor={medicion.area_natural || ''} opciones={SI_NO} onChange={(valor) => poner('area_natural', valor)} />
          <Lista etiqueta="Especie Pinus patula" valor={medicion.pinus_patula || ''} opciones={SI_NO} onChange={(valor) => poner('pinus_patula', valor)} />
        </> : null}
        {aniosDeclarados(datosTecnicos, 'mantenimiento').map((anio) => (
          <section className="tramo" key={anio}>
            <h3>Mantenimiento {anio} ({declarado(datosTecnicos, `mantenimiento_${anio}`)} ha)</h3>
            <Numero etiqueta="Sobrevivencia (%)" valor={sobrevivenciaAnio(medicion, 'ps', anio)} onChange={(valor) => poner(`ps_${anio}_sobrevivencia`, valor)} />
          </section>
        ))}
        {navidad ? <>
          <Lista etiqueta="Navideña en comercialización" valor={medicion.comercializacion || ''} opciones={SI_NO} onChange={(valor) => poner('comercializacion', valor)} />
          <Lista etiqueta="Siniestro con baja de densidad" valor={medicion.siniestro || ''} opciones={SI_NO} onChange={(valor) => poner('siniestro', valor)} />
          <label className="campo">Especie de la plantación navideña<input value={medicion.especies || ''} onChange={(evento) => poner('especies', evento.target.value)} /></label>
        </> : null}
        <TablaEspecies modo="plantas" filas={filasDesdeTexto(medicion.inventario, 'plantas')} onChange={(filas) => poner('inventario', JSON.stringify(filas))} />
        <p className="nota" style={{ gridColumn: '1 / -1' }}>Cada fila es una especie y sus plantas vistas. Los empleos no se anotan aquí.</p>
      </> : null}
    </div>
  );
}
