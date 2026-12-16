import { useState } from 'react';
import { TablaEspecies, esEntero, filasDesdeTexto, filasEspecie, inventarioLimpio, type FilaEspecie } from './especiesVisita';
import { MapaRestauracion } from './MapaRestauracion';
import { cabeEnPredio, hectareasDe, leerAnillo, leerAnillos, type Vertice } from './restauracionGeometria';

export type TonoParametro = 'cumple' | 'no_cumple' | 'registra' | 'no_aplica' | 'prioridad';
export type FilaParametro = { parametro: string; medido: string; umbral: string; tono: TonoParametro; etiqueta: string };
export type ContextoParametros = {
  programa: string;
  tipo: string;
  datosTecnicos: Record<string, string>;
  medicion: Record<string, string>;
  certificado?: boolean;
};

const ETIQUETA: Record<TonoParametro, string> = {
  cumple: 'Cumple', no_cumple: 'No cumple', registra: 'Se registra', no_aplica: 'No aplica', prioridad: 'Prioridad',
};
const CLASE: Record<TonoParametro, string> = {
  cumple: 'estado', no_cumple: 'estado no', registra: 'estado espera', no_aplica: 'estado vacio', prioridad: 'estado espera',
};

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

function fila(parametro: string, medido: string, umbral: string, tono: TonoParametro, etiqueta = ETIQUETA[tono]): FilaParametro {
  return { parametro, medido, umbral, tono, etiqueta };
}

function pendiente(parametro: string, umbral: string): FilaParametro {
  return fila(parametro, 'Sin registrar', umbral, 'no_aplica', 'Sin registrar');
}

function siNo(valor: string | undefined) {
  if (valor === 'si') return 'Sí';
  if (valor === 'no') return 'No';
  return '';
}

type Tramo = { concepto?: string; zona?: string; densidad?: string; edad?: string; cobertura?: string; sobrevivencia?: string };

const CONCEPTOS_CARBONO = [
  { clave: 'maderable', nombre: 'Plantación maderable', campo: 'maderable' },
  { clave: 'navideno', nombre: 'Plantación navideña', campo: 'navideno' },
  { clave: 'reforestacion', nombre: 'Reforestación', campo: 'reforestacion' },
];
const ZONAS_CARBONO = [
  { valor: 'templada', nombre: 'Templada', texto: 'zona templada' },
  { valor: 'semiarida', nombre: 'Semiárida', texto: 'zona semiárida' },
  { valor: 'tropical', nombre: 'Bosque tropical caducifolio', texto: 'bosque tropical caducifolio' },
];
const FORMACIONES = [
  { valor: 'templado', nombre: 'Bosque templado', texto: 'bosque templado', minimo: 50 },
  { valor: 'tropical', nombre: 'Bosque tropical caducifolio', texto: 'bosque tropical caducifolio', minimo: 40 },
  { valor: 'semiarida', nombre: 'Vegetación semiárida', texto: 'vegetación semiárida', minimo: 40 },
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
  const clave = `rhf_${anio}_zona`;
  if (clave in medicion) return medicion[clave] || '';
  return medicion.zona_climatica || '';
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
    RHF: ['cobertura_copa', 'cambio_suelo', 'tipo_vegetacion', 'plantas_vistas', 'obras_suelo'],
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

function evaluarCarbono(ctx: ContextoParametros): FilaParametro[] {
  const filas: FilaParametro[] = [];
  const conceptos = conceptosDeclarados(ctx.datosTecnicos);
  conceptos.forEach((concepto) => {
    const hectareas = declarado(ctx.datosTecnicos, concepto.campo);
    const titulo = `${concepto.nombre} (${hectareas} ha)`;
    const zonas = zonasDelConcepto(ctx.medicion, concepto.clave);
    if (!zonas.length) {
      filas.push(pendiente(`Zona en ${titulo}`, 'Templada, semiárida o bosque tropical caducifolio'));
      return;
    }
    zonas.forEach((zona) => {
      const texto = ZONAS_CARBONO.find((item) => item.valor === zona)?.texto || zona;
      const minima = zona === 'templada' ? 60 : 50;
      const densidad = numero(medidaTramo(ctx.medicion, concepto.clave, zona, 'densidad'));
      const edad = numero(medidaTramo(ctx.medicion, concepto.clave, zona, 'edad'));
      const cobertura = numero(medidaTramo(ctx.medicion, concepto.clave, zona, 'cobertura'));
      const umbralDensidad = `Mínimo ${minima} % en ${texto}`;
      filas.push(densidad == null ? pendiente(`Densidad en ${titulo}, ${texto}`, umbralDensidad) : fila(`Densidad en ${titulo}, ${texto}`, `${densidad} %`, umbralDensidad, densidad >= minima && densidad <= 100 ? 'cumple' : 'no_cumple'));
      filas.push(edad == null ? pendiente(`Edad en ${titulo}, ${texto}`, 'Mínimo 4 años') : fila(`Edad en ${titulo}, ${texto}`, `${edad} años`, 'Mínimo 4 años', edad >= 4 ? 'cumple' : 'no_cumple'));
      if (concepto.clave === 'reforestacion') {
        const tope = zona === 'templada' ? 30 : 20;
        const umbral = `Menor que ${tope} % en ${texto}`;
        filas.push(cobertura == null ? pendiente(`Cobertura en ${titulo}, ${texto}`, umbral) : fila(`Cobertura en ${titulo}, ${texto}`, `${cobertura} %`, umbral, cobertura < tope ? 'cumple' : 'no_cumple'));
      } else {
        filas.push(cobertura == null ? pendiente(`Cobertura en ${titulo}, ${texto}`, '0 % de bosque natural') : fila(`Cobertura en ${titulo}, ${texto}`, `${cobertura} %`, '0 % de bosque natural', cobertura === 0 ? 'cumple' : 'no_cumple'));
      }
    });
  });
  const incendio = siNo(ctx.medicion.incendio);
  filas.push(!incendio ? pendiente('Incendio', 'Inelegible si hubo incendio esta temporada o la anterior') : fila('Incendio', incendio, 'Inelegible si hubo incendio esta temporada o la anterior', ctx.medicion.incendio === 'no' ? 'cumple' : 'no_cumple'));
  const otro = siNo(ctx.medicion.compensacion_carbono);
  filas.push(!otro ? pendiente('Otro pago de carbono', 'El polígono no debe estar en otro pago por captura de carbono') : fila('Otro pago de carbono', otro, 'El polígono no debe estar en otro pago por captura de carbono', ctx.medicion.compensacion_carbono === 'no' ? 'cumple' : 'no_cumple'));
  return filas;
}

function porcentajeDe(valor: number | null) {
  return valor != null && valor >= 0 && valor <= 100;
}

function evaluarPsa(ctx: ContextoParametros): FilaParametro[] {
  const formaciones = formacionesDe(ctx.medicion);
  const alta = numero(ctx.medicion.cuenca_alta);
  const media = numero(ctx.medicion.cuenca_media);
  const altaDomina = porcentajeDe(alta) && (alta as number) > 50;
  const mediaDomina = !altaDomina && porcentajeDe(media) && (media as number) > 50;
  const superficie = declarado(ctx.datosTecnicos, 'superficie_estatal');
  const filas: FilaParametro[] = [];
  if (!formaciones.length) filas.push(pendiente('Formación forestal', 'De 50 a 100 % en bosque templado. En tropical o semiárida, de 40 a 100 %'));
  formaciones.forEach((formacion) => {
    const info = FORMACIONES.find((item) => item.valor === formacion);
    const cobertura = numero(coberturaFormacion(ctx.medicion, formacion));
    const umbral = info ? `De ${info.minimo} a 100 % en ${info.texto}` : 'De 50 a 100 % en bosque templado. En tropical o semiárida, de 40 a 100 %';
    filas.push(cobertura == null || !info ? pendiente(`Cobertura en ${info?.texto || formacion}`, umbral) : fila(`Cobertura en ${info.texto}`, `${cobertura} %`, umbral, cobertura >= info.minimo && cobertura <= 100 ? 'cumple' : 'no_cumple'));
  });
  filas.push(superficiePsa(superficie, alta, media, Boolean(ctx.certificado)));
  const partesFuera = (alta != null && !porcentajeDe(alta)) || (media != null && !porcentajeDe(media));
  const sumaDeMas = porcentajeDe(alta) && porcentajeDe(media) && (alta as number) + (media as number) > 100;
  const umbralCuenca = 'Cada parte va de 0 a 100 % y entre las dos no pasan de 100 %. Si una supera 50 %, esa prioridad domina';
  if (alta == null || media == null) filas.push(pendiente('Cuenca', umbralCuenca));
  else if (partesFuera || sumaDeMas) filas.push(fila('Cuenca', `${alta} % alta y ${media} % media o baja`, umbralCuenca, 'no_cumple'));
  else filas.push(fila('Cuenca', `${alta} % alta y ${media} % media o baja`, umbralCuenca, altaDomina || mediaDomina ? 'prioridad' : 'registra', altaDomina ? 'Prioridad 1, cuenca alta' : mediaDomina ? 'Prioridad 2, cuenca media o baja' : 'Sin parte dominante'));
  const incendio = siNo(ctx.medicion.incendio);
  filas.push(!incendio ? pendiente('Incendio', 'Inelegible si hubo incendio esta temporada o la anterior') : fila('Incendio', incendio, 'Inelegible si hubo incendio esta temporada o la anterior', ctx.medicion.incendio === 'no' ? 'cumple' : 'no_cumple'));
  const marcas: [string, string, string][] = [
    ['tala', 'Tala clandestina', 'No excluye. Sin tala suma 8 puntos y con tala suma 5'],
    ['plagas', 'Plagas o enfermedades', 'No excluye. Sin plaga suma 5 puntos y con plaga suma 3'],
    ['cambio_suelo', 'Cambio de uso de suelo', 'No excluye. Sirve para priorizar, junto con el análisis cartográfico'],
  ];
  marcas.forEach(([clave, titulo, umbral]) => {
    const texto = siNo(ctx.medicion[clave]);
    filas.push(!texto ? pendiente(titulo, umbral) : fila(titulo, texto, umbral, 'registra'));
  });
  const agua = ctx.medicion.clase_agua;
  const nombreAgua = agua === 'permanente' ? 'Río o arroyo permanente' : agua === 'intermitente' ? 'Presa, lago, laguna, bordo o corriente intermitente' : agua === 'ninguno' ? 'Ninguno' : '';
  filas.push(!nombreAgua ? pendiente('Cuerpo de agua', 'No excluye. Río permanente suma 10, cuerpo o corriente intermitente suma 7, ninguno suma 5') : fila('Cuerpo de agua', nombreAgua, 'No excluye. Río permanente suma 10, cuerpo o corriente intermitente suma 7, ninguno suma 5', 'registra'));
  filas.push(medidaVolumen('Lluvia del periodo', ctx.medicion.lluvia, 'mm', 'Alimenta el volumen infiltrado. No se escribe el metro cúbico'));
  filas.push(medidaVolumen('Infiltración del suelo', ctx.medicion.infiltracion, 'mm/h', 'Alimenta el volumen infiltrado. No se escribe el metro cúbico'));
  const pendienteCampo = numero(ctx.medicion.pendiente);
  filas.push(pendienteCampo == null ? pendiente('Pendiente', 'De 0 a 100 %. Alimenta el volumen infiltrado') : fila('Pendiente', `${pendienteCampo} %`, 'De 0 a 100 %. Alimenta el volumen infiltrado', porcentajeDe(pendienteCampo) ? 'registra' : 'no_cumple'));
  return filas;
}

function superficiePsa(superficie: number | null, alta: number | null, media: number | null, certificado: boolean): FilaParametro {
  const altaDomina = porcentajeDe(alta) && (alta as number) > 50;
  const mediaDomina = !altaDomina && porcentajeDe(media) && (media as number) > 50;
  const topeAlta = certificado ? '450 ha en cuenca alta con certificado' : '400 ha en cuenca alta';
  if (!altaDomina && !mediaDomina) {
    const umbral = `Mínimo 20 ha. ${topeAlta} o 300 ha en cuenca media o baja solo si esa parte del campo supera 50 %`;
    if (superficie == null || alta == null || media == null) return pendiente('Superficie', umbral);
    return fila('Superficie', `${superficie} ha. Cuenca alta ${alta} %. Cuenca media o baja ${media} %`, umbral, superficie >= 20 ? 'cumple' : 'no_cumple');
  }
  const maximo = mediaDomina ? 300 : certificado ? 450 : 400;
  const donde = mediaDomina ? 'en cuenca media o baja' : certificado ? 'en cuenca alta con certificado' : 'en cuenca alta';
  const parte = mediaDomina ? media : alta;
  const umbral = `Mínimo 20 ha. Máximo ${maximo} ha ${donde}, porque el campo marca ${parte} %`;
  if (superficie == null) return pendiente('Superficie', umbral);
  return fila('Superficie', `${superficie} ha, con ${parte} % ${donde}`, umbral, superficie >= 20 && superficie <= maximo ? 'cumple' : 'no_cumple');
}

function medidaVolumen(titulo: string, valor: string | undefined, unidad: string, umbral: string): FilaParametro {
  const medida = numero(valor);
  if (medida == null) return pendiente(titulo, umbral);
  return fila(titulo, `${medida} ${unidad}`, umbral, medida >= 0 ? 'registra' : 'no_cumple');
}

function evaluarRestauracion(ctx: ContextoParametros): FilaParametro[] {
  const cobertura = numero(ctx.medicion.cobertura_copa);
  const superficie = declarado(ctx.datosTecnicos, 'superficie_total');
  const cambio = siNo(ctx.medicion.cambio_suelo);
  const filas: FilaParametro[] = [];
  filas.push(cobertura == null ? pendiente('Cobertura arbórea', 'Máximo 49 %') : fila('Cobertura arbórea', `${cobertura} %`, 'Máximo 49 %', cobertura <= 49 ? 'cumple' : 'no_cumple'));
  filas.push(!cambio ? pendiente('Cambio de uso de suelo', 'El predio no debe haber pasado de uso forestal a otra actividad') : fila('Cambio de uso de suelo', cambio, 'El predio no debe haber pasado de uso forestal a otra actividad', ctx.medicion.cambio_suelo === 'no' ? 'cumple' : 'no_cumple'));
  filas.push(superficie == null ? pendiente('Superficie solicitada', 'Mínimo 0.5 ha') : fila('Superficie solicitada', `${superficie} ha`, 'Mínimo 0.5 ha', superficie >= 0.5 ? 'cumple' : 'no_cumple'));
  const poligonos = Object.keys(ctx.medicion).filter((clave) => /^poligono_\d+$/.test(clave)).sort((a, b) => Number(a.split('_')[1]) - Number(b.split('_')[1]));
  (poligonos.length ? poligonos : ['poligono_1']).forEach((clave, indice) => {
    const valor = numero(ctx.medicion[clave]);
    const titulo = `Polígono ${indice + 1}`;
    filas.push(valor == null ? pendiente(titulo, 'Cada polígono mínimo 0.25 ha') : fila(titulo, `${valor} ha`, 'Cada polígono mínimo 0.25 ha', valor >= 0.25 ? 'cumple' : 'no_cumple'));
  });
  const modalidadDos = (declarado(ctx.datosTecnicos, 'modalidad_dos') || 0) > 0 || (declarado(ctx.datosTecnicos, 'bosques_agua') || 0) > 0;
  if (modalidadDos) {
    const vegetacion = (ctx.medicion.tipo_vegetacion || '').trim();
    filas.push(!vegetacion ? pendiente('Tipo de vegetación', 'En modalidad dos y Bosques de agua define la planta del diagnóstico') : fila('Tipo de vegetación', vegetacion, 'En modalidad dos y Bosques de agua define la planta del diagnóstico', 'registra'));
  }
  aniosDeclarados(ctx.datosTecnicos, 'preservacion').forEach((anio) => {
    const hectareas = declarado(ctx.datosTecnicos, `preservacion_${anio}`);
    const zona = zonaPreservacion(ctx.medicion, anio);
    const sobrevivencia = numero(sobrevivenciaAnio(ctx.medicion, 'rhf', anio));
    const minimo = zona === 'templada' ? 70 : zona === 'calida' ? 40 : null;
    const umbral = minimo == null ? 'Mínimo 70 % en zona templada y 40 % en zona cálida' : `Mínimo ${minimo} % en zona ${zona === 'templada' ? 'templada' : 'cálida'}`;
    const titulo = `Sobrevivencia de la preservación ${anio} (${hectareas} ha)`;
    filas.push(sobrevivencia == null || minimo == null ? pendiente(titulo, umbral) : fila(titulo, `${sobrevivencia} %`, umbral, sobrevivencia >= minimo ? 'cumple' : 'no_cumple'));
  });
  const modalidadUno = declarado(ctx.datosTecnicos, 'modalidad_uno') || 0;
  filas.push(fila('Modalidad uno', modalidadUno > 0 ? `${modalidadUno} ha` : '0 ha', 'La visita valida el PTRFI solo cuando se solicita. No hay lista publicada de obras de suelo', modalidadUno > 0 ? 'registra' : 'no_aplica', modalidadUno > 0 ? 'Se valida el PTRFI' : 'No aplica'));
  return filas;
}

function evaluarPlantaciones(ctx: ContextoParametros): FilaParametro[] {
  const tipos = ['maderable', 'navideno', 'agave', 'celulosico', 'dendroenergeticos', 'follaje', 'biocombustible', 'agroforestal', 'otros'];
  const comercial = declarado(ctx.datosTecnicos, 'comercial');
  const desglose = suma(ctx.datosTecnicos, tipos);
  const conceptoI = comercial != null && comercial > 0 ? comercial : desglose;
  const conceptoII = suma(ctx.datosTecnicos, ['mantenimiento_2023', 'mantenimiento_2024', 'mantenimiento_2025']);
  const navidad = declarado(ctx.datosTecnicos, 'superficie_navidad') || 0;
  const exento = ctx.tipo === 'nucleo_agrario' || ctx.tipo === 'persona_juridica';
  const filas: FilaParametro[] = [];
  if (conceptoI > 0) {
    filas.push(fila('Superficie del concepto I', `${conceptoI} ha`, 'De 1 a 150 ha', conceptoI >= 1 && conceptoI <= 150 ? 'cumple' : 'no_cumple'));
    const poligonos = numero(ctx.medicion.numero_poligonos);
    const tope = conceptoI <= 1 ? 2 : 5;
    if (exento) filas.push(poligonos == null ? pendiente('Polígonos del concepto I', 'El tope no aplica a núcleos, sociedades, asociaciones u organizaciones') : fila('Polígonos del concepto I', `${poligonos} polígonos`, 'El tope no aplica a núcleos, sociedades, asociaciones u organizaciones', 'no_aplica', 'No aplica'));
    else filas.push(poligonos == null ? pendiente('Polígonos del concepto I', `En 1 ha, máximo 2. En más de 1 ha, máximo 5`) : fila('Polígonos del concepto I', `${poligonos} polígonos`, `En 1 ha, máximo 2. En más de 1 ha, máximo 5`, poligonos <= tope ? 'cumple' : 'no_cumple'));
    const preparacion = siNo(ctx.medicion.preparacion_terreno);
    filas.push(!preparacion ? pendiente('Preparación del terreno', 'Si se prepara el terreno del concepto I, debe hacerse antes de establecer la plantación') : fila('Preparación del terreno', preparacion, 'Si se prepara el terreno del concepto I, debe hacerse antes de establecer la plantación', 'registra'));
    const anp = siNo(ctx.medicion.area_natural);
    const pino = siNo(ctx.medicion.pinus_patula);
    filas.push(!anp || !pino ? pendiente('Pinus patula en ANP federal', 'En un ANP federal no se establece Pinus patula') : fila('Pinus patula en ANP federal', anp === 'Sí' && pino === 'Sí' ? 'ANP federal y Pinus patula' : 'La prohibición no aplica', 'En un ANP federal no se establece Pinus patula', ctx.medicion.area_natural === 'si' && ctx.medicion.pinus_patula === 'si' ? 'no_cumple' : 'cumple'));
  }
  if (conceptoII > 0) {
    filas.push(fila('Superficie del concepto II', `${conceptoII} ha`, 'De 0.5 a 150 ha', conceptoII >= 0.5 && conceptoII <= 150 ? 'cumple' : 'no_cumple'));
    aniosDeclarados(ctx.datosTecnicos, 'mantenimiento').forEach((anio) => {
      const hectareas = declarado(ctx.datosTecnicos, `mantenimiento_${anio}`);
      const sobrevivencia = numero(sobrevivenciaAnio(ctx.medicion, 'ps', anio));
      const titulo = `Sobrevivencia del mantenimiento ${anio} (${hectareas} ha)`;
      filas.push(sobrevivencia == null ? pendiente(titulo, 'Mínimo 50 %') : fila(titulo, `${sobrevivencia} %`, 'Mínimo 50 %', sobrevivencia >= 50 ? 'cumple' : 'no_cumple'));
    });
  }
  if (navidad > 0) {
    filas.push(fila('Superficie navideña', `${navidad} ha`, 'Mínimo 0.5 ha. Este concepto no paga recurso económico', navidad >= 0.5 ? 'cumple' : 'no_cumple'));
    const comercializacion = siNo(ctx.medicion.comercializacion);
    const siniestro = siNo(ctx.medicion.siniestro);
    const condicion = !comercializacion || !siniestro ? '' : ctx.medicion.comercializacion === 'si' ? 'En comercialización' : ctx.medicion.siniestro === 'si' ? 'Con siniestro' : 'Sin comercialización y sin siniestro';
    filas.push(!condicion ? pendiente('Condición de la navideña', 'Debe estar en comercialización o haber tenido un siniestro que baje la densidad') : fila('Condición de la navideña', condicion, 'Debe estar en comercialización o haber tenido un siniestro que baje la densidad', ctx.medicion.comercializacion === 'si' || ctx.medicion.siniestro === 'si' ? 'cumple' : 'no_cumple'));
    const especie = (ctx.medicion.especies || '').trim().toLowerCase();
    const preferente = /abies religiosa|pseudotsuga|ayacahuite/.test(especie);
    filas.push(!especie ? pendiente('Especie navideña', 'Preferentes: Abies religiosa, Pseudotsuga y Pinus ayacahuite') : fila('Especie navideña', ctx.medicion.especies.trim(), 'Preferentes: Abies religiosa, Pseudotsuga y Pinus ayacahuite', preferente ? 'cumple' : 'registra', preferente ? 'Preferente' : 'No es preferente'));
  }
  return filas.length ? filas : [fila('Conceptos de la solicitud', 'Sin hectáreas de plantación', 'La visita revisa el concepto que ya trae la solicitud', 'no_aplica')];
}

export function evaluarManejo(superficie: string, anp: string, permitido: string, sobreposicion: string, certificado: boolean): FilaParametro[] {
  const arbolada = numero(superficie);
  const filas: FilaParametro[] = [];
  filas.push(arbolada == null ? pendiente('Superficie arbolada factible', 'Debe existir superficie arbolada factible para el aprovechamiento') : fila('Superficie arbolada factible', `${arbolada} ha`, 'Debe existir superficie arbolada factible para el aprovechamiento', arbolada > 0 ? 'cumple' : 'no_cumple'));
  const anpTexto = siNo(anp);
  const permitidoTexto = siNo(permitido);
  filas.push(!anpTexto || (anp === 'si' && !permitidoTexto) ? pendiente('ANP federal', 'Si el predio está en un ANP federal, el aprovechamiento debe estar permitido') : fila('ANP federal', anp === 'no' ? 'No' : `Sí, y el aprovechamiento ${permitido === 'si' ? 'está permitido' : 'no está permitido'}`, 'Si el predio está en un ANP federal, el aprovechamiento debe estar permitido', anp === 'si' && permitido === 'no' ? 'no_cumple' : 'cumple'));
  const encima = siNo(sobreposicion);
  filas.push(!encima ? pendiente('Sobreposición', 'El polígono no debe encimarse con otro predio o con otro programa') : fila('Sobreposición', encima, 'El polígono no debe encimarse con otro predio o con otro programa', sobreposicion === 'no' ? 'cumple' : 'no_cumple'));
  filas.push(fila('Certificación FSC', certificado ? 'Solicitada' : 'No solicitada', 'Si se solicita, el certificado se revisa como documento', certificado ? 'registra' : 'no_aplica', certificado ? 'Se revisa el documento' : 'No aplica'));
  return filas;
}

export function evaluarParametros(ctx: ContextoParametros): FilaParametro[] {
  if (ctx.programa === 'CC') return evaluarCarbono(ctx);
  if (ctx.programa === 'PSA') return evaluarPsa(ctx);
  if (ctx.programa === 'RHF') return evaluarRestauracion(ctx);
  if (ctx.programa === 'PS') return evaluarPlantaciones(ctx);
  return [];
}

export function fueraDeParametros(filas: FilaParametro[]) {
  return filas.some((item) => item.tono === 'no_cumple');
}

const NOTAS: Record<string, string> = {
  CC: 'Los umbrales salen de la convocatoria de Capturando Carbono. La delegación no escribe el 60 %, el 50 %, el 30 %, el 20 % ni los 4 años. Si un parámetro no cumple, esa parte queda fuera de la superficie factible.',
  PSA: 'ANP, índice INECC, APCRMA, acuífero, certificado, vulnerabilidad, apoyos del año anterior y otro pago por servicios ambientales se califican en gabinete. No se capturan en esta visita.',
  RHF: 'La modalidad uno solo valida el proyecto técnico cuando se solicita. Las reglas no publican una lista de obras de suelo.',
  PS: 'Cada año de mantenimiento tiene su sobrevivencia. La especie navideña preferente no está prohibida.',
  MFS: 'Los rangos de puntaje, la primera cosecha, la zona de alto potencial, la comunidad indígena y la sanción de PROFEPA se califican en gabinete con el expediente. No forman un recorrido de campo.',
};

export function TablaParametros({ filas, programa }: { filas: FilaParametro[]; programa: string }) {
  if (!filas.length) return null;
  return (
    <div className="parametros-visita">
      <div className="part-heading"><strong>Parámetros de la convocatoria</strong></div>
      {fueraDeParametros(filas) ? <p><span className="estado no">Fuera de los parámetros</span></p> : filas.some((item) => item.tono === 'cumple' || item.tono === 'prioridad') ? <p><span className="estado">Dentro de los parámetros registrados</span></p> : null}
      <table className="parametros">
        <thead><tr><th>Parámetro</th><th>Medido</th><th>Umbral</th><th>Resultado</th></tr></thead>
        <tbody>
          {filas.map((item) => (
            <tr key={item.parametro}>
              <td>{item.parametro}</td>
              <td>{item.medido}</td>
              <td>{item.umbral}</td>
              <td><span className={CLASE[item.tono]}>{item.etiqueta}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
      {NOTAS[programa] ? <p className="nota">{NOTAS[programa]}</p> : null}
    </div>
  );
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
        <p className="nota" style={{ gridColumn: '1 / -1' }}>La lluvia, la infiltración y la pendiente, con la cuenca y el polígono, alimentan el volumen infiltrado. El metro cúbico no se escribe aquí.</p>
      </> : null}
      {programa === 'RHF' ? <>
        <Numero etiqueta="Cobertura arbórea (%)" valor={medicion.cobertura_copa || ''} onChange={(valor) => poner('cobertura_copa', valor)} />
        <Lista etiqueta="Cambio de uso de suelo forestal" valor={medicion.cambio_suelo || ''} opciones={SI_NO} onChange={(valor) => poner('cambio_suelo', valor)} />
        <Lista etiqueta="Tipo de vegetación" valor={medicion.tipo_vegetacion || ''} opciones={[{ valor: 'Bosque templado', nombre: 'Bosque templado' }, { valor: 'Bosque tropical', nombre: 'Bosque tropical' }, { valor: 'Otra vegetación forestal', nombre: 'Otra vegetación forestal' }]} onChange={(valor) => poner('tipo_vegetacion', valor)} />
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
