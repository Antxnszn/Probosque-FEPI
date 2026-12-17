const ANIOS = ['2023', '2024', '2025'] as const;
const ZONAS = ['templada', 'calida'] as const;

type ConceptoPlanta = { clave: string; nombre: string; anio: string | null };

const CONCEPTOS: ConceptoPlanta[] = [
  { clave: 'modalidad_dos', nombre: 'Modalidad dos', anio: null },
  { clave: 'bosques_agua', nombre: 'Bosques de Agua', anio: null },
  { clave: 'preservacion_2023', nombre: 'Preservación 2023', anio: '2023' },
  { clave: 'preservacion_2024', nombre: 'Preservación 2024', anio: '2024' },
  { clave: 'preservacion_2025', nombre: 'Preservación 2025', anio: '2025' },
];

export type LineaPlanta = { etiqueta: string; valor: string };

function numeroDe(valor: string | undefined) {
  const limpio = (valor || '').trim().replace(',', '.');
  if (!limpio) return null;
  const numero = Number(limpio);
  return Number.isFinite(numero) ? numero : Number.NaN;
}

function hectareasDe(datos: Record<string, string>, clave: string) {
  const numero = numeroDe(datos[clave]);
  return numero != null && numero > 0 ? numero : 0;
}

function zonaDe(medicion: Record<string, string>, anio: string | null) {
  return anio ? medicion[`rhf_${anio}_zona`] || '' : medicion.zona_climatica || '';
}

function bandaTemplada(cobertura: number) {
  if (cobertura < 0 || cobertura > 49) return null;
  if (cobertura <= 30) return [600, 800] as const;
  if (cobertura >= 31) return [250, 400] as const;
  return null;
}

function plantasDe(hectareas: number, porHectarea: number) {
  return Math.round(hectareas * porHectarea);
}

function rango(minimo: number, maximo: number) {
  const texto = (valor: number) => valor.toLocaleString('es-MX');
  return `${texto(minimo)} a ${texto(maximo)} plantas`;
}

function pedidos(datos: Record<string, string>) {
  return CONCEPTOS.filter((concepto) => hectareasDe(datos, concepto.clave) > 0);
}

export function mensajePlantaRestauracion(datos: Record<string, string>, medicion: Record<string, string>) {
  const conceptos = pedidos(datos);
  if (!conceptos.length) return '';
  const coberturaTexto = (medicion.cobertura_copa || '').trim();
  if (!coberturaTexto) return 'Indica la cobertura arbórea. De ahí sale la planta.';
  const cobertura = numeroDe(coberturaTexto);
  if (cobertura == null || Number.isNaN(cobertura) || cobertura < 0 || cobertura > 100) {
    return 'La cobertura arbórea tiene que ser un porcentaje de 0 a 100.';
  }
  if (conceptos.some((concepto) => concepto.anio == null) && !ZONAS.includes(medicion.zona_climatica as typeof ZONAS[number])) {
    return 'Indica la zona climática del predio.';
  }
  for (const anio of ANIOS) {
    if (hectareasDe(datos, `preservacion_${anio}`) > 0 && !ZONAS.includes(medicion[`rhf_${anio}_zona`] as typeof ZONAS[number])) {
      return `Indica la zona climática de la preservación ${anio}.`;
    }
  }
  return '';
}

export function lineasPlantaRestauracion(datos: Record<string, string>, medicion: Record<string, string>): LineaPlanta[] {
  const conceptos = pedidos(datos);
  const cobertura = numeroDe(medicion.cobertura_copa);
  if (!conceptos.length || cobertura == null || Number.isNaN(cobertura) || cobertura < 0 || cobertura > 100) return [];
  const lineas: LineaPlanta[] = [];
  const totales: [number, number][] = [];
  let completos = true;
  for (const concepto of conceptos) {
    const hectareas = hectareasDe(datos, concepto.clave);
    const etiqueta = `${concepto.nombre}, ${hectareas} ha`;
    const zona = zonaDe(medicion, concepto.anio);
    if (zona !== 'templada' && zona !== 'calida') {
      completos = false;
      continue;
    }
    if (zona === 'calida') {
      completos = false;
      lineas.push({ etiqueta, valor: 'La Gaceta no separa el mínimo y el máximo' });
      continue;
    }
    if (cobertura > 49) {
      completos = false;
      lineas.push({ etiqueta, valor: 'No hay rango: la cobertura pasa de 49 %' });
      continue;
    }
    const banda = bandaTemplada(cobertura);
    if (!banda) {
      completos = false;
      lineas.push({ etiqueta, valor: 'La tabla no publica el tramo entre 30 y 31 %' });
      continue;
    }
    const inferior = plantasDe(hectareas, banda[0]);
    const superior = plantasDe(hectareas, banda[1]);
    totales.push([inferior, superior]);
    lineas.push({ etiqueta, valor: rango(inferior, superior) });
  }
  if (completos && totales.length === conceptos.length) {
    lineas.push({
      etiqueta: 'Rango del predio',
      valor: rango(totales.reduce((suma, par) => suma + par[0], 0), totales.reduce((suma, par) => suma + par[1], 0)),
    });
  }
  return lineas;
}
