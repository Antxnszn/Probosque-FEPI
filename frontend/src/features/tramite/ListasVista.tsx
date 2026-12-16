import { Fragment, useEffect, useRef, useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { Cascaron } from './Cascaron';
import { abrirDocumento, apiTramite, leerCuenta, PROGRAMAS } from './cliente';
import { medicionInicial } from './parametrosVisita';

const ORDEN = ['CC', 'PSA', 'RHF', 'PS', 'MFS'] as const;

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

const GRUPOS: Record<string, string> = {
  mujeres_pueblos_indigenas: 'mujeres y pueblos indígenas',
  afromexicanas: 'personas afromexicanas',
  enfermedades_cronicas: 'enfermedades crónico degenerativas',
  victimas: 'víctimas u ofendidas',
  repatriadas: 'personas repatriadas',
  cuidadoras: 'mujeres cuidadoras',
};

const ORDEN_GRUPO = ['mujeres_pueblos_indigenas', 'afromexicanas', 'enfermedades_cronicas', 'victimas', 'repatriadas', 'cuidadoras'];

const MINIMO: Record<string, number> = { CC: 1, PSA: 20, PS: 0.5 };

// Suma de los montos de las listas FO-PB-516 de personas beneficiarias, convocatoria 2026.
// El presupuesto de egresos del organismo no publica estas cinco bolsas por separado.
const BOLSA: Record<string, number> = {
  CC: 7_941_680,
  PSA: 148_901_391,
  RHF: 27_395_045,
  PS: 3_743_600,
  MFS: 4_058_600,
};

type Fila = {
  id: number;
  programa: string;
  folio?: string;
  nombre_predio?: string;
  municipio?: string;
  delegacion?: string;
  grupo?: string;
  tiene_certificado?: boolean;
  datos_tecnicos?: Record<string, string>;
  informe_visita?: { datos?: Record<string, string | string[] | { concepto?: string; zona?: string }> } | null;
  dictamen_juridico?: string;
  dictamen_tecnico?: string;
  dictamen_superficie?: { superficie_factible?: string | null; superficie_asignada?: string | null; puntuacion?: number } | null;
  superficie_ha?: number;
  resolucion?: { resultado: string; acuerdo?: string } | null;
  entregado_en?: string | null;
  creado_en?: string | null;
  convocatoria_id?: number;
};

type Lista = 'factible' | 'no_factible' | 'pendiente';
type Corte = 'beneficiario' | 'espera' | 'sin_cuota';

type Cerrada = {
  fila: Fila;
  motivo: string;
  hectareas: number | null;
  tope: number | null;
  monto: number | null;
  detalle: string;
  corte: Corte | null;
};

function mensaje(error: unknown) {
  return error instanceof Error ? error.message : 'No se pudo completar la operación';
}

function fechaDe(fila: Fila) {
  return fila.entregado_en || fila.creado_en || '';
}

function textoFecha(valor: string) {
  if (!valor) return 'Sin fecha de registro';
  const fecha = new Date(valor);
  if (Number.isNaN(fecha.getTime())) return valor;
  return fecha.toLocaleString('es-MX', { dateStyle: 'medium', timeStyle: 'short' });
}

function gruposDe(valor?: string) {
  return (valor || '').split(',').map((item) => item.trim()).filter((item) => item && item !== 'ninguno').map((item) => GRUPOS[item] || item);
}

function superficieDictamen(fila: Fila) {
  const dictamen = fila.dictamen_superficie;
  const asignada = numeroCampo(dictamen?.superficie_asignada);
  if (asignada != null) return asignada;
  return numeroCampo(dictamen?.superficie_factible);
}

function superficieUsada(fila: Fila, ajustes: Record<number, string>) {
  const escrito = ajustes[fila.id];
  if (escrito != null && escrito.trim() !== '') {
    const numero = Number(escrito.replace(',', '.'));
    if (Number.isFinite(numero) && numero >= 0) return numero;
  }
  return superficieDictamen(fila);
}

type Lugar = { claves: number[]; texto: string };

function planoVisita(fila: Fila) {
  return medicionInicial((fila.informe_visita?.datos || {}) as Parameters<typeof medicionInicial>[0]);
}

function numeroCampo(valor: unknown) {
  if (typeof valor === 'number') return Number.isFinite(valor) ? valor : null;
  if (typeof valor !== 'string' || valor.trim() === '') return null;
  const numero = Number(valor.replace(',', '.'));
  return Number.isFinite(numero) ? numero : null;
}

function campoTecnico(fila: Fila, clave: string) {
  return numeroCampo(fila.datos_tecnicos?.[clave]) || 0;
}

function rangoGrupo(fila: Fila) {
  const ids = (fila.grupo || '').split(',').map((item) => item.trim()).filter((item) => ORDEN_GRUPO.includes(item));
  if (!ids.length) return 0;
  return ORDEN_GRUPO.length - Math.min(...ids.map((item) => ORDEN_GRUPO.indexOf(item)));
}

function textoGrupo(fila: Fila) {
  const nombres = gruposDe(fila.grupo);
  return nombres.length ? `grupo de ${nombres.join(', ')}` : 'sin grupo de preferencia';
}

function diaDe(fila: Fila) {
  return fechaDe(fila).slice(0, 10);
}

function lugarCc(fila: Fila): Lugar {
  const reforestacion = campoTecnico(fila, 'reforestacion') > 0 ? 2 : (campoTecnico(fila, 'maderable') > 0 || campoTecnico(fila, 'navideno') > 0) ? 1 : 0;
  const grupo = rangoGrupo(fila);
  const concepto = reforestacion === 2
    ? 'pide reforestación, que las reglas ponen delante de la plantación'
    : reforestacion === 1
      ? 'pide plantación maderable o navideña'
      : 'no trae hectáreas de reforestación ni de plantación';
  return {
    claves: [reforestacion, grupo],
    texto: `Regla 8.1.2: ${concepto}; ${textoGrupo(fila)}. El apoyo de años anteriores, el riesgo de deforestación, la tala, el área natural, la cuenca y la zona urbana no están en el expediente. Si empatan, gana quien envió primero.`,
  };
}

function coberturaPsa(plano: Record<string, string>) {
  const formaciones = plano.psa_formaciones
    ? plano.psa_formaciones.split(',').map((item) => item.trim()).filter(Boolean)
    : (['templado', 'tropical', 'semiarida'].includes(plano.zona_forestal) ? [plano.zona_forestal] : []);
  const tabla: Record<string, number> = { templado: 8, tropical: 5, semiarida: 3 };
  const nombres: Record<string, string> = { templado: 'bosque templado', tropical: 'bosque tropical', semiarida: 'vegetación semiárida' };
  let mejor = -1;
  let puntos = 0;
  let nombre = '';
  formaciones.forEach((formacion) => {
    const cobertura = numeroCampo(plano[`psa_${formacion}_cobertura`] ?? (plano.zona_forestal === formacion ? plano.cobertura_forestal : ''));
    const minimo = formacion === 'templado' ? 50 : 40;
    if (cobertura == null || cobertura < minimo || cobertura > 100 || cobertura <= mejor) return;
    mejor = cobertura;
    puntos = tabla[formacion] || 0;
    nombre = nombres[formacion] || formacion;
  });
  return mejor < 0 ? null : { puntos, nombre: `cobertura de ${nombre} ${puntos}`, alta: mejor >= 75 };
}

function aguaPsa(clase: string) {
  if (clase === 'permanente' || clase === 'corriente') return { puntos: 10, nombre: clase === 'corriente' ? 'corriente 10' : 'río permanente 10', rio: 1 };
  if (clase === 'intermitente') return { puntos: 7, nombre: 'agua intermitente 7', rio: 0 };
  if (clase === 'ninguno') return { puntos: 5, nombre: 'sin cuerpo de agua 5', rio: 0 };
  return null;
}

function lugarPsa(fila: Fila): Lugar {
  const plano = planoVisita(fila);
  const partes: string[] = [];
  let puntos = 0;
  const cobertura = coberturaPsa(plano);
  if (cobertura) {
    puntos += cobertura.puntos;
    partes.push(cobertura.nombre);
  }
  if (plano.tala === 'no') { puntos += 8; partes.push('sin tala 8'); }
  else if (plano.tala === 'si') { puntos += 5; partes.push('con tala 5'); }
  if (plano.plagas === 'no') { puntos += 5; partes.push('sin plaga 5'); }
  else if (plano.plagas === 'si') { puntos += 3; partes.push('con plaga 3'); }
  const agua = aguaPsa(plano.clase_agua || '');
  if (agua) {
    puntos += agua.puntos;
    partes.push(agua.nombre);
  }
  if ((fila.grupo || '').trim()) {
    const mujer = (fila.grupo || '').split(',').map((item) => item.trim()).includes('mujeres_pueblos_indigenas');
    puntos += mujer ? 5 : 3;
    partes.push(mujer ? 'mujer o indígena 5' : 'sin ese grupo 3');
  }
  puntos += fila.tiene_certificado ? 14 : 5;
  partes.push(fila.tiene_certificado ? 'certificado 14' : 'sin certificado 5');
  const dano = ['incendio', 'tala', 'plagas'].filter((clave) => plano[clave] === 'no').length;
  const guardada = puntuacionGuardada(fila);
  const orden = guardada ?? puntos;
  return {
    claves: [orden, agua?.rio || 0, cobertura?.alta ? 1 : 0, plano.cambio_suelo === 'si' ? 1 : 0, dano, rangoGrupo(fila)],
    texto: guardada != null
      ? `${guardada} puntos de gabinete guardados en el dictamen. La visita suma ${puntos}: ${partes.join(', ') || 'sin renglones'}. Si empatan, se usan el río, la cobertura, el cambio de uso, el menor daño y el grupo.`
      : `${puntos} puntos de la tabla publicada que ya están en la visita: ${partes.join(', ')}. Área natural, índice de deforestación, acuífero, apoyo anterior y otro pago se califican en gabinete y no suman aquí. Si empatan los puntos, se usan el río, la cobertura de 75 a 100 %, el cambio de uso, el menor daño y el grupo. Después gana quien envió primero.`,
  };
}

function lugarRhf(fila: Fila): Lugar {
  const plano = planoVisita(fila);
  const cobertura = numeroCampo(plano.cobertura_copa);
  const baja = cobertura != null && cobertura >= 0 && cobertura <= 30 ? 1 : 0;
  const anios = ['2023', '2024', '2025'].map((anio) => numeroCampo(plano[`rhf_${anio}_sobrevivencia`])).filter((valor): valor is number => valor != null);
  const sobre = Math.max(0, ...anios, numeroCampo(plano.sobrevivencia) ?? 0);
  const uno = campoTecnico(fila, 'modalidad_uno') > 0 ? 1 : 0;
  const superficie = superficieDictamen(fila) || 0;
  const grupo = rangoGrupo(fila);
  const partes = [
    baja ? 'cobertura de 0 a 30 %' : 'sin cobertura en el rango de 0 a 30 %',
    sobre ? `sobrevivencia de ${sobre} %` : 'sin sobrevivencia',
    uno ? 'modalidad uno' : 'sin modalidad uno',
    textoGrupo(fila),
  ];
  return {
    claves: [baja, sobre, uno, superficie, grupo],
    texto: `En Restauración el recurso se asigna por la fecha de registro. En el mismo día se prefiere ${partes.join(', ')} y la mayor superficie. Cuenca, manantial y suelo preparado no están en el expediente.`,
  };
}

function lugarPs(fila: Fila): Lugar {
  const plano = planoVisita(fila);
  const suelo = plano.preparacion_terreno === 'si' ? 1 : 0;
  const grupo = rangoGrupo(fila);
  const siniestro = plano.siniestro === 'si' ? 1 : 0;
  const partes = [
    suelo ? 'suelo acondicionado' : 'sin acondicionamiento de suelo',
    textoGrupo(fila),
    siniestro ? 'siniestro registrado' : 'sin siniestro',
  ];
  return {
    claves: [suelo, grupo, siniestro],
    texto: `Regla 8.1.2: ${partes.join('; ')}. La plantación anterior cumplida al 100 % no está en el expediente. Si empatan, gana quien envió primero.`,
  };
}

function lugarMfs(fila: Fila): Lugar {
  const superficie = superficieDictamen(fila) || 0;
  const grupo = rangoGrupo(fila);
  const guardada = puntuacionGuardada(fila);
  return {
    claves: guardada != null ? [guardada, superficie, grupo] : [superficie, grupo],
    texto: guardada != null
      ? `${guardada} puntos de gabinete guardados en el dictamen. Si empatan, gana la mayor superficie factible y después ${textoGrupo(fila)}.`
      : `La puntuación de gabinete todavía no está en el dictamen. Con lo capturado, el lugar lo da la mayor superficie factible (${superficie.toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha) y después ${textoGrupo(fila)}. Si empatan, gana quien envió primero.`,
  };
}

function organoDe(programa: string) {
  if (programa === 'PSA') return 'Comité Técnico del FIPASAHEM';
  if (programa === 'MFS') return 'Comité de Manejo Forestal Sustentable';
  return 'Comité de Admisión';
}

function puntuacionGuardada(fila: Fila) {
  const valor = fila.dictamen_superficie?.puntuacion;
  return typeof valor === 'number' ? valor : null;
}

function lugarDe(programa: string, fila: Fila): Lugar {
  if (programa === 'PSA') return lugarPsa(fila);
  if (programa === 'RHF') return lugarRhf(fila);
  if (programa === 'PS') return lugarPs(fila);
  if (programa === 'MFS') return lugarMfs(fila);
  return lugarCc(fila);
}

function compararLugar(programa: string, a: Fila, b: Fila) {
  if (programa === 'RHF') {
    const dia = diaDe(a).localeCompare(diaDe(b));
    if (dia) return dia;
  }
  const izquierda = lugarDe(programa, a).claves;
  const derecha = lugarDe(programa, b).claves;
  const largo = Math.max(izquierda.length, derecha.length);
  for (let indice = 0; indice < largo; indice += 1) {
    const diferencia = (derecha[indice] || 0) - (izquierda[indice] || 0);
    if (diferencia) return diferencia;
  }
  return fechaDe(a).localeCompare(fechaDe(b)) || a.id - b.id;
}

function factores(programa: string, fila: Fila) {
  return lugarDe(programa, fila).texto;
}

function clasificar(fila: Fila): { lista: Lista; motivo: string } {
  if (fila.dictamen_juridico === 'no_procedente') return { lista: 'no_factible', motivo: 'Dictamen jurídico no procedente.' };
  if (fila.dictamen_tecnico === 'no_factible') return { lista: 'no_factible', motivo: 'Dictamen técnico no factible.' };
  if (fila.dictamen_juridico !== 'procedente' || fila.dictamen_tecnico !== 'factible') return { lista: 'pendiente', motivo: 'Faltan uno o los dos dictámenes.' };
  return { lista: 'factible', motivo: 'Procedente y factible.' };
}

function pesos(valor: number) {
  return valor.toLocaleString('es-MX', { style: 'currency', currency: 'MXN', maximumFractionDigits: 0 });
}

function numeroDato(valor?: string) {
  if (valor == null || valor.trim() === '') return null;
  const numero = Number(valor.replace(',', '.'));
  return Number.isFinite(numero) ? numero : null;
}

function medicionDe(fila: Fila) {
  const datos = fila.informe_visita?.datos || {};
  const plano: Record<string, string> = {};
  Object.entries(datos).forEach(([clave, valor]) => {
    if (typeof valor === 'string') plano[clave] = valor;
  });
  return plano;
}

function escalar(partes: { ha: number; cuota: number; nombre: string }[], tope: number | null) {
  const suma = partes.reduce((total, parte) => total + parte.ha, 0);
  const factor = tope != null && suma > 0 && tope < suma ? tope / suma : 1;
  const monto = partes.reduce((total, parte) => total + parte.ha * factor * parte.cuota, 0);
  const detalle = partes.map((parte) => `${parte.nombre}: ${(parte.ha * factor).toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha`).join('. ');
  return { monto, detalle };
}

function montoDe(fila: Fila, hectareas: number | null): { monto: number | null; detalle: string } {
  const datos = fila.datos_tecnicos || {};
  const programa = (fila.programa || '').toUpperCase();
  if (programa === 'CC') {
    if (hectareas == null) return { monto: null, detalle: 'Falta la superficie para aplicar la cuota de $2,000 por hectárea.' };
    const pagables = Math.min(hectareas, 200);
    return { monto: pagables * 2000, detalle: `Cuota publicada de $2,000 por hectárea${pagables < hectareas ? ', hasta el máximo de 200 ha' : ''}.` };
  }
  if (programa === 'PSA') {
    const medicion = medicionDe(fila);
    const alta = numeroDato(medicion.cuenca_alta);
    const media = numeroDato(medicion.cuenca_media);
    const certificado = Boolean(fila.tiene_certificado);
    const altaDomina = alta != null && alta > 50;
    const mediaDomina = !altaDomina && media != null && media > 50;
    if (!altaDomina && !mediaDomina) return { monto: null, detalle: 'Falta la cuenca de la visita para elegir entre $3,500, $3,600, $1,500 y $1,700 por hectárea.' };
    const cuota = altaDomina ? (certificado ? 3600 : 3500) : (certificado ? 1700 : 1500);
    const maximo = altaDomina ? (certificado ? 450 : 400) : 300;
    if (hectareas == null) return { monto: null, detalle: 'Falta la superficie para aplicar la cuota de la cuenca.' };
    const pagables = Math.min(hectareas, maximo);
    return { monto: pagables * cuota, detalle: `${altaDomina ? 'Cuenca alta' : 'Cuenca media o baja'}${certificado ? ' con certificado' : ''}: ${pesos(cuota)} por hectárea.` };
  }
  if (programa === 'RHF') {
    const partes = [
      { ha: numeroDato(datos.modalidad_uno) || 0, cuota: 30000, nombre: 'Modalidad uno a $30,000' },
      { ha: numeroDato(datos.modalidad_dos) || 0, cuota: 14000, nombre: 'Modalidad dos a $14,000' },
      { ha: numeroDato(datos.bosques_agua) || 0, cuota: 3500, nombre: 'Bosques de agua a $3,500' },
      { ha: (numeroDato(datos.preservacion_2023) || 0) + (numeroDato(datos.preservacion_2024) || 0) + (numeroDato(datos.preservacion_2025) || 0), cuota: 3000, nombre: 'Preservación a $3,000' },
    ].filter((parte) => parte.ha > 0);
    if (!partes.length) return { monto: null, detalle: 'La solicitud no trae hectáreas por modalidad.' };
    const cuenta = escalar(partes, hectareas);
    return { monto: cuenta.monto, detalle: cuenta.detalle };
  }
  if (programa === 'PS') {
    const establecimiento = ['maderable', 'navideno', 'agave', 'celulosico', 'dendroenergeticos', 'follaje', 'biocombustible', 'agroforestal', 'otros']
      .reduce((total, clave) => total + (numeroDato(datos[clave]) || 0), 0);
    const comercial = establecimiento > 0 ? establecimiento : (numeroDato(datos.comercial) || 0);
    const mantenimiento = (numeroDato(datos.mantenimiento_2023) || 0) + (numeroDato(datos.mantenimiento_2024) || 0) + (numeroDato(datos.mantenimiento_2025) || 0);
    const navidad = numeroDato(datos.superficie_navidad) || 0;
    const partes = [
      { ha: comercial, cuota: 10000, nombre: 'Establecimiento a $10,000' },
      { ha: mantenimiento, cuota: 5000, nombre: 'Mantenimiento a $5,000' },
      { ha: navidad, cuota: 0, nombre: 'Navidad, sin recurso en efectivo' },
    ].filter((parte) => parte.ha > 0);
    if (!partes.length) return { monto: null, detalle: 'La solicitud no trae hectáreas por concepto.' };
    const cuenta = escalar(partes, hectareas);
    return { monto: cuenta.monto, detalle: cuenta.detalle };
  }
  if (programa === 'MFS') {
    const conceptos: { monto: number; detalle: string }[] = [];
    const maderable = datos.etf_maderable === 'si';
    const noMaderable = datos.etf_no_maderable === 'si' || datos.etf_pmf === 'si';
    if (datos.etf_dtu === 'si') conceptos.push({ monto: 175000, detalle: 'Documento técnico unificado, $175,000.' });
    else if (datos.etf_uma === 'si') conceptos.push({ monto: 30000, detalle: 'Unidad de manejo de vida silvestre, $30,000.' });
    else if (datos.etf_informe === 'si' && !maderable && !noMaderable) conceptos.push({ monto: 30000, detalle: 'Informe preventivo, $30,000.' });
    else if (maderable || noMaderable) {
      if (hectareas == null) return { monto: null, detalle: 'Falta la superficie para ubicar el estudio en la tabla de montos.' };
      if (!maderable && noMaderable) conceptos.push({ monto: 25000, detalle: 'Estudio no maderable, $25,000.' });
      else if (hectareas > 250) conceptos.push({ monto: noMaderable ? 175000 : 165000, detalle: noMaderable ? 'Maderable y no maderable, más de 250 ha, $175,000.' : 'Maderable, más de 250 ha, $165,000.' });
      else if (hectareas > 95) conceptos.push({ monto: noMaderable ? 75000 : 65000, detalle: noMaderable ? 'Maderable y no maderable, de más de 95 a 250 ha, $75,000.' : 'Maderable, de más de 95 a 250 ha, $65,000.' });
      else if (hectareas > 7) conceptos.push({ monto: 30000, detalle: 'Estudio de más de 7 y hasta 95 ha, $30,000.' });
      else return { monto: null, detalle: 'La tabla de estudios maderables empieza arriba de 7 ha.' };
    }
    if (datos.fsc_grupal === 'si') conceptos.push({ monto: 600000, detalle: 'Certificación grupal: la tabla publica $600,000 del grupo.' });
    if (datos.fsc_cadena === 'si') conceptos.push({ monto: 140000, detalle: 'Cadena de custodia: $60,000 de acompañamiento y $80,000 de certificación.' });
    if (datos.fsc_mantenimiento_grupal === 'si') conceptos.push({ monto: 130000, detalle: 'Mantenimiento grupal: la tabla publica $130,000 del grupo.' });
    if (datos.fsc_mantenimiento_cadena === 'si') conceptos.push({ monto: 95600, detalle: 'Mantenimiento de cadena de custodia, $95,600.' });
    if (datos.fsc_ecosistemicos === 'si') conceptos.push({ monto: 20000, detalle: 'Servicios ecosistémicos, $20,000.' });
    if (!conceptos.length) return { monto: null, detalle: 'La solicitud no trae el concepto de la tabla de montos.' };
    return { monto: conceptos.reduce((total, concepto) => total + concepto.monto, 0), detalle: conceptos.map((concepto) => concepto.detalle).join(' ') };
  }
  return { monto: null, detalle: 'Este programa no tiene cuota publicada en la solicitud.' };
}

function dictamenesListos(fila: Fila) {
  const juridico = (fila.dictamen_juridico || '').trim();
  const tecnico = (fila.dictamen_tecnico || '').trim();
  if (juridico === 'no_procedente') return true;
  return juridico === 'procedente' && (tecnico === 'factible' || tecnico === 'no_factible');
}

function recorrer(programa: string, filas: Fila[], ajustes: Record<number, string>, bolsas: Record<string, number>, saldos?: Record<string, number>) {
  const propias = filas.filter((fila) => (fila.programa || '').toUpperCase() === programa && dictamenesListos(fila));
  const noFactibles: { fila: Fila; motivo: string }[] = [];
  const ordenadas: Cerrada[] = [];
  let pendientes = 0;
  propias.forEach((fila) => {
    const clase = clasificar(fila);
    if (clase.lista === 'pendiente') {
      pendientes += 1;
      return;
    }
    if (clase.lista === 'no_factible') {
      noFactibles.push({ fila, motivo: clase.motivo });
      return;
    }
    const hectareas = superficieUsada(fila, ajustes);
    const cuenta = montoDe(fila, hectareas);
    ordenadas.push({ fila, motivo: clase.motivo, hectareas, tope: superficieDictamen(fila), monto: cuenta.monto, detalle: cuenta.detalle, corte: null });
  });
  ordenadas.sort((a, b) => compararLugar(programa, a.fila, b.fila));
  const bolsa = (saldos ?? bolsas)[programa] ?? bolsas[programa] ?? BOLSA[programa] ?? 0;
  let queda = bolsa;
  let cortado = false;
  ordenadas.forEach((item) => {
    const minimo = MINIMO[(item.fila.programa || '').toUpperCase()];
    const sinPago = item.hectareas != null && (item.hectareas <= 0 || (minimo != null && item.hectareas < minimo));
    if (cortado) {
      item.corte = 'espera';
      if (sinPago) item.monto = 0;
      return;
    }
    if (sinPago) {
      item.corte = 'espera';
      item.monto = 0;
      const piso = minimo == null ? 'sin superficie asignada' : `debajo del mínimo pagable de ${minimo} ha`;
      item.detalle = `${item.detalle} Sigue factible. La superficie asignada queda ${piso}, así que no recibe recurso y pasa a espera. Quienes van después conservan su lugar.`;
      return;
    }
    if (item.monto == null) {
      item.corte = 'sin_cuota';
      return;
    }
    if (item.monto <= queda) {
      item.corte = 'beneficiario';
      queda -= item.monto;
      return;
    }
    cortado = true;
    item.corte = 'espera';
  });
  return { ordenadas, noFactibles, pendientes, queda, bolsa };
}

function etiquetaCorte(corte: Corte | null) {
  if (corte === 'beneficiario') return <span className="estado">Beneficiario</span>;
  if (corte === 'espera') return <span className="estado espera">Espera</span>;
  return <span className="estado vacio">Sin cuota</span>;
}

function TablaPrograma({ programa, filas, ajustes, bolsas, saldos, onAjuste }: { programa: string; filas: Fila[]; ajustes: Record<number, string>; bolsas: Record<string, number>; saldos: Record<string, number>; onAjuste?: (id: number, valor: string) => void }) {
  const recorrido = recorrer(programa, filas, ajustes, bolsas, saldos);
  const conRecurso = recorrido.ordenadas.filter((item) => item.corte === 'beneficiario').length;
  const enEspera = recorrido.ordenadas.filter((item) => item.corte === 'espera').length;
  return (
    <section className="bloque">
      <div className="consulta-cabecera">
        <div>
          <h2>{PROGRAMAS[programa] || programa}</h2>
          <p className="nota">{CRITERIOS[programa]}</p>
        </div>
        <span className="estado">{pesos(recorrido.bolsa)} bolsa del ejercicio</span>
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
                <td>{factores(programa, item.fila)}</td>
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
                {recorrido.ordenadas.map((item) => (
                  <tr key={item.fila.id}>
                    <td>{item.fila.folio || 'Sin folio'}<br />{item.fila.nombre_predio || 'Sin predio'}</td>
                    <td>{item.tope == null ? 'Sin superficie en el dictamen' : `${item.tope.toLocaleString('es-MX', { maximumFractionDigits: 2 })} ha. ${item.detalle}`}</td>
                    <td>
                      <input
                        aria-label={`Ajuste de ${item.fila.folio || item.fila.id}`}
                        value={ajustes[item.fila.id] ?? (item.tope == null ? '' : String(item.tope))}
                        onChange={(evento) => {
                          const escrito = evento.target.value;
                          const numero = Number(escrito.replace(',', '.'));
                          if (item.tope != null && Number.isFinite(numero) && numero > item.tope) onAjuste(item.fila.id, String(item.tope));
                          else onAjuste(item.fila.id, escrito);
                        }}
                        style={{ width: 88 }}
                      />
                    </td>
                    <td>{item.monto == null ? 'Sin cuota' : pesos(item.monto)}</td>
                  </tr>
                ))}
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
            {recorrido.noFactibles.map((item) => (
              <tr key={item.fila.id}>
                <td>{item.fila.folio || 'Sin folio'}</td>
                <td>{item.fila.nombre_predio || 'Sin predio'}</td>
                <td>{item.fila.municipio || '—'}</td>
                <td><span className="estado no">{item.motivo}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
        {recorrido.noFactibles.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay solicitudes no factibles en este programa.</p> : null}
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

type Asiento = { id: string; nombre: string };
type ComitePrograma = { votos: Asiento[]; voz: Asiento[]; nota: string; reglamento?: boolean };

const COMITES: Record<string, ComitePrograma> = {
  CC: {
    votos: [
      { id: 'presidencia', nombre: 'Presidencia' },
      { id: 'secretaria', nombre: 'Secretaría técnica' },
      { id: 'conafor', nombre: 'CONAFOR' },
      { id: 'semarnat', nombre: 'SEMARNAT' },
      { id: 'chapingo', nombre: 'Universidad Autónoma Chapingo' },
      { id: 'colegio', nombre: 'Colegio de Profesionistas Forestales' },
      { id: 'ampf', nombre: 'Asociación Mexicana de Profesionales Forestales' },
      { id: 'pmc', nombre: 'Programa Mexicano del Carbono' },
      { id: 'ejidos', nombre: 'Ejidos, comunes y productores forestales' },
    ],
    voz: [
      { id: 'contraloria', nombre: 'Contraloría. Tiene que estar presente.' },
      { id: 'finanzas', nombre: 'Finanzas' },
      { id: 'juridica', nombre: 'Unidad Jurídica' },
      { id: 'coordinacion', nombre: 'Coordinación de delegaciones' },
      { id: 'area', nombre: 'Área del programa. Trae el cálculo y no aprueba.' },
    ],
    nota: 'Las reglas nombran ocho vocales y publican siete. El quórum usa los nueve asientos con nombre: la mitad más uno es 5. También tienen que estar la presidencia, la secretaría técnica y la contraloría.',
  },
  RHF: {
    votos: [
      { id: 'presidencia', nombre: 'Presidencia' },
      { id: 'secretaria', nombre: 'Secretaría técnica' },
      { id: 'conafor', nombre: 'CONAFOR' },
      { id: 'semarnat', nombre: 'SEMARNAT' },
      { id: 'chapingo', nombre: 'Universidad Autónoma Chapingo' },
      { id: 'uaemex', nombre: 'Universidad Autónoma del Estado de México' },
      { id: 'ejidos', nombre: 'Ejidos, comunes y productores forestales' },
    ],
    voz: [
      { id: 'contraloria', nombre: 'Contraloría. Tiene que estar presente.' },
      { id: 'finanzas', nombre: 'Finanzas' },
      { id: 'juridica', nombre: 'Unidad Jurídica' },
      { id: 'coordinacion', nombre: 'Coordinación de delegaciones' },
      { id: 'area', nombre: 'Área del programa. Trae el cálculo y no aprueba.' },
    ],
    nota: 'La mitad más uno de los siete asientos con voto es 4. También tienen que estar la presidencia, la secretaría técnica y la contraloría.',
  },
  PS: {
    votos: [
      { id: 'presidencia', nombre: 'Presidencia' },
      { id: 'secretaria', nombre: 'Secretaría técnica' },
      { id: 'conafor', nombre: 'CONAFOR' },
      { id: 'semarnat', nombre: 'SEMARNAT' },
      { id: 'chapingo', nombre: 'Universidad Autónoma Chapingo' },
      { id: 'uaemex', nombre: 'Universidad Autónoma del Estado de México' },
      { id: 'ejidos', nombre: 'Ejidos, comunes y productores forestales' },
    ],
    voz: [
      { id: 'contraloria', nombre: 'Contraloría. Tiene que estar presente.' },
      { id: 'finanzas', nombre: 'Finanzas' },
      { id: 'juridica', nombre: 'Unidad Jurídica' },
      { id: 'coordinacion', nombre: 'Coordinación de delegaciones' },
      { id: 'area', nombre: 'Área del programa. Trae el cálculo y no aprueba.' },
    ],
    nota: 'La mitad más uno de los siete asientos con voto es 4. También tienen que estar la presidencia, la secretaría técnica y la contraloría.',
  },
  MFS: {
    votos: [
      { id: 'presidencia', nombre: 'Presidencia' },
      { id: 'secretaria', nombre: 'Secretaría técnica' },
      { id: 'conafor', nombre: 'CONAFOR' },
      { id: 'semarnat', nombre: 'SEMARNAT' },
      { id: 'colegio', nombre: 'Colegio de Profesionistas Forestales' },
      { id: 'ampf', nombre: 'Asociación Mexicana de Profesionales Forestales' },
      { id: 'ejidos', nombre: 'Ejidos, comunes y productores forestales' },
      { id: 'camara', nombre: 'Cámara Nacional de la Industria Maderera' },
      { id: 'uaemex', nombre: 'Universidad Autónoma del Estado de México' },
    ],
    voz: [
      { id: 'contraloria', nombre: 'Contraloría. Tiene que estar presente.' },
      { id: 'finanzas', nombre: 'Finanzas' },
      { id: 'juridica', nombre: 'Unidad Jurídica' },
      { id: 'proteccion', nombre: 'Dirección de Protección Forestal' },
      { id: 'coordinacion', nombre: 'Coordinación de delegaciones' },
      { id: 'area', nombre: 'Área del programa. Trae el cálculo y no aprueba.' },
    ],
    nota: 'La mitad más uno de los nueve asientos con voto es 5. También tienen que estar la presidencia, la secretaría técnica y la contraloría.',
  },
  PSA: {
    votos: [],
    voz: [],
    reglamento: true,
    nota: 'Esta lista la aprueba el Comité Técnico del FIPASAHEM. Las reglas de operación no publican los asientos: los nombra el Código Financiero y el reglamento interno.',
  },
};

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

function cuerpoAcuse(programa: string, sesion: string, acuerdo: string, fecha: string) {
  const comite = COMITES[programa];
  const marcas = leerMarcas(programa);
  const asientos = [...comite.votos, ...comite.voz].map((asiento) => ({
    id: asiento.id,
    presencia: marcas[asiento.id]?.presencia || '',
    voto: marcas[asiento.id]?.presencia === 'estuvo' ? marcas[asiento.id]?.voto || '' : '',
  }));
  if (comite.reglamento) asientos.push({ id: 'reglamento', presencia: marcas.reglamento?.presencia || '', voto: '' });
  return { programa, sesion, acuerdo, fecha, asientos };
}

function abrirAcuse(programa: string, sesion: string, acuerdo: string, fecha: string) {
  return abrirDocumento('/comite/acuse', cuerpoAcuse(programa, sesion, acuerdo, fecha));
}

function VotoSesion({ programa }: { programa: string }) {
  const comite = COMITES[programa];
  const [marcas, setMarcas] = useState<Record<string, Marca>>(() => leerMarcas(programa));
  const [actas, setActas] = useState<Record<string, boolean>>(() => leerJson<Record<string, boolean>>(CLAVE_ACTAS, {}));
  const [sesion, setSesion] = useState(() => leerActa(programa).sesion);
  const [acuerdo, setAcuerdo] = useState(() => leerActa(programa).acuerdo);
  const [fecha, setFecha] = useState(() => leerActa(programa).fecha);
  const quorum = Math.floor(comite.votos.length / 2) + 1;
  const presentes = comite.votos.filter((asiento) => marcas[asiento.id]?.presencia === 'estuvo').length;
  const aprueban = comite.votos.filter((asiento) => marcas[asiento.id]?.voto === 'aprueba').length;
  const noAprueban = comite.votos.filter((asiento) => marcas[asiento.id]?.voto === 'no_aprueba').length;
  const abstenciones = comite.votos.filter((asiento) => marcas[asiento.id]?.voto === 'abstencion').length;
  const obligados = marcas.presidencia?.presencia === 'estuvo' && marcas.secretaria?.presencia === 'estuvo' && marcas.contraloria?.presencia === 'estuvo';
  const valida = comite.reglamento ? marcas.reglamento?.presencia === 'estuvo' : presentes >= quorum && obligados && aprueban >= quorum;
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
    abrirAcuse(programa, datos.sesion, datos.acuerdo, datos.fecha).catch((causa) => setAvisoAcuse(causa instanceof Error ? causa.message : 'El acta quedó firmada. El acuse no se pudo abrir.'));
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

  useEffect(() => {
    setMarcas(leerMarcas(programa));
    const acta = leerActa(programa);
    setSesion(acta.sesion);
    setAcuerdo(acta.acuerdo);
    setFecha(acta.fecha);
    setActas(leerJson<Record<string, boolean>>(CLAVE_ACTAS, {}));
  }, [programa]);

  function asiento(item: Asiento, conVoto: boolean) {
    const presencia = marcas[item.id]?.presencia;
    const voto = marcas[item.id]?.voto;
    return (
      <article className="asiento" key={item.id}>
        <strong>{item.nombre}</strong>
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
      <h2>Voto de la sesión de {organoDe(programa)}</h2>
      <p className="nota">{comite.nota} El acta reúne beneficiarios, espera y no factibles de este programa. Cada programa firma la suya.</p>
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
        {actas[programa] ? <Link className="btn btn-primary" to="/tramite/comite/resultados">Ver la publicación de {CORTO[programa]}</Link> : <button type="button" className="btn btn-primary" disabled={!valida || !actaLista} onClick={firmar}>Firmar acta de {CORTO[programa]}</button>}
        {actas[programa] ? <button type="button" className="btn btn-outline" onClick={() => abrirAcuse(programa, sesion.trim(), acuerdo.trim(), fecha).catch((causa) => setAvisoAcuse(causa instanceof Error ? causa.message : 'El acuse no se pudo abrir.'))}>Acuse de asistencia y votación</button> : null}
        {actas[programa] ? <button type="button" className="btn btn-outline" onClick={abrirOtra}>Abrir otra sesión</button> : null}
        {valida ? <span className="estado">Sesión válida</span> : <span className="estado espera">{!comite.reglamento && presentes >= quorum && obligados ? 'Faltan aprobaciones' : 'Sesión sin quórum'}</span>}
      </div>
      {avisoAcuse ? <p className="aviso">{avisoAcuse}</p> : null}
    </section>
  );
}

function ajustesGuardados(filas: Fila[]) {
  const inicial: Record<number, string> = {};
  filas.forEach((fila) => {
    const texto = fila.dictamen_superficie?.superficie_asignada;
    if (texto != null && String(texto).trim() !== '') inicial[fila.id] = String(texto);
  });
  return inicial;
}

function resumenTarjeta(programa: string, filas: Fila[], ajustes: Record<number, string>, bolsas: Record<string, number>, saldos: Record<string, number>) {
  const recorrido = recorrer(programa, filas, ajustes, bolsas, saldos);
  const conRecurso = recorrido.ordenadas.filter((item) => item.corte === 'beneficiario').length;
  const enEspera = recorrido.ordenadas.filter((item) => item.corte === 'espera').length;
  return `${conRecurso} con recurso, ${enEspera} en espera`;
}

export function ListasCalculadas({ ajustar, votar = false }: { ajustar: boolean; votar?: boolean }) {
  const [filas, setFilas] = useState<Fila[]>([]);
  const [ajustes, setAjustes] = useState<Record<number, string>>({});
  const [bolsas, setBolsas] = useState<Record<string, number>>(BOLSA);
  const [saldos, setSaldos] = useState<Record<string, number>>(BOLSA);
  const [programa, setPrograma] = useState<string>('CC');
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);
  const esperas = useRef<Record<number, number>>({});

  useEffect(() => {
    Promise.all([
      apiTramite<Fila[]>('/listas/solicitudes'),
      apiTramite<{ programas: { programa: string; techo: number; queda: number }[] }>('/finanzas/presupuesto?programa=CC'),
    ]).then(([datos, presupuesto]) => {
      setFilas(datos);
      setAjustes(ajustesGuardados(datos));
      const techos = { ...BOLSA };
      const libres = { ...BOLSA };
      presupuesto.programas.forEach((item) => {
        techos[item.programa] = item.techo;
        libres[item.programa] = item.queda;
      });
      setBolsas(techos);
      setSaldos(libres);
    }).catch((causa) => setError(mensaje(causa))).finally(() => setCargando(false));
  }, []);

  return (
    <>
      {error ? <p className="aviso">{error}</p> : null}
      {cargando ? <p>Cargando solicitudes...</p> : (
        <>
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
                <strong>{pesos(saldos[clave] ?? 0)}</strong>
                <small>{CORTO[clave]}</small>
                <small>{resumenTarjeta(clave, filas, ajustes, bolsas, saldos)}</small>
              </button>
            ))}
          </div>
          <p className="nota">La cifra de cada apartado es la bolsa del ejercicio, la misma de la tarjeta de Finanzas. La sección de abajo recorre la lista con esa bolsa. No la compara con un techo anterior ni la presenta como lo que sobró.</p>
          <TablaPrograma
            programa={programa}
            filas={filas}
            ajustes={ajustes}
            bolsas={bolsas}
            saldos={saldos}
            onAjuste={ajustar ? (id, valor) => {
              setAjustes((actual) => ({ ...actual, [id]: valor }));
              window.clearTimeout(esperas.current[id]);
              esperas.current[id] = window.setTimeout(() => {
                apiTramite(`/listas/solicitudes/${id}/superficie`, { method: 'PUT', body: JSON.stringify({ superficie: valor }) }).catch((causa) => setError(mensaje(causa)));
              }, 400);
            } : undefined}
          />
          {votar ? <VotoSesion programa={programa} /> : null}
        </>
      )}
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

function porqueEspera(item: Cerrada) {
  if (item.corte === 'sin_cuota') return 'Sigue factible y no hay cuota publicada para calcular el monto.';
  if (item.detalle.includes('pasa a espera')) return 'Sigue factible y la superficie asignada no recibe recurso.';
  return 'El monto ya no cabe en lo que queda. Desde este lugar, los siguientes también pasan a espera.';
}

function renglonesPublicados(recorrido: ReturnType<typeof recorrer>) {
  const beneficiarios = recorrido.ordenadas.filter((item) => item.corte === 'beneficiario');
  const espera = recorrido.ordenadas.filter((item) => item.corte === 'espera' || item.corte === 'sin_cuota');
  return [
    ...beneficiarios.map((item) => ({
      solicitud_id: item.fila.id,
      corte: 'beneficiario',
      modalidad: modalidadDe(item.fila),
      superficie: item.hectareas == null ? null : String(item.hectareas),
      monto: item.monto == null ? null : String(item.monto),
      motivo: '',
      lugar: null,
    })),
    ...espera.map((item) => ({
      solicitud_id: item.fila.id,
      corte: 'espera',
      modalidad: modalidadDe(item.fila),
      superficie: item.hectareas == null ? null : String(item.hectareas),
      monto: item.monto == null ? null : String(item.monto),
      motivo: porqueEspera(item),
      lugar: recorrido.ordenadas.indexOf(item) + 1,
    })),
    ...recorrido.noFactibles.map((item) => ({
      solicitud_id: item.fila.id,
      corte: 'no_factible',
      modalidad: '',
      superficie: null,
      monto: null,
      motivo: item.motivo,
      lugar: null,
    })),
  ];
}

function modalidadDe(fila: Fila) {
  const datos = fila.datos_tecnicos || {};
  const programa = (fila.programa || '').toUpperCase();
  const nombres: string[] = [];
  if (programa === 'CC') {
    if (numeroDato(datos.reforestacion)) nombres.push('Reforestación');
    if (numeroDato(datos.maderable)) nombres.push('Maderable');
    if (numeroDato(datos.navideno)) nombres.push('Navideña');
  } else if (programa === 'RHF') {
    if (numeroDato(datos.modalidad_uno)) nombres.push('Modalidad uno');
    if (numeroDato(datos.modalidad_dos)) nombres.push('Modalidad dos');
    if (numeroDato(datos.bosques_agua)) nombres.push('Bosques de agua');
    if ((numeroDato(datos.preservacion_2023) || 0) + (numeroDato(datos.preservacion_2024) || 0) + (numeroDato(datos.preservacion_2025) || 0) > 0) nombres.push('Preservación');
  } else if (programa === 'PS') {
    if (['maderable', 'navideno', 'agave', 'celulosico', 'dendroenergeticos', 'follaje', 'biocombustible', 'agroforestal', 'otros', 'comercial'].some((clave) => (numeroDato(datos[clave]) || 0) > 0)) nombres.push('Establecimiento');
    if ((numeroDato(datos.mantenimiento_2023) || 0) + (numeroDato(datos.mantenimiento_2024) || 0) + (numeroDato(datos.mantenimiento_2025) || 0) > 0) nombres.push('Mantenimiento');
    if (numeroDato(datos.superficie_navidad)) nombres.push('Navidad');
  } else if (programa === 'MFS') {
    if (datos.etf_maderable === 'si') nombres.push('Estudio maderable');
    if (datos.etf_no_maderable === 'si' || datos.etf_pmf === 'si') nombres.push('Estudio no maderable');
    if (datos.etf_dtu === 'si') nombres.push('Documento técnico unificado');
    if (datos.fsc_grupal === 'si' || datos.fsc_cadena === 'si' || datos.fsc_mantenimiento_grupal === 'si' || datos.fsc_mantenimiento_cadena === 'si' || datos.fsc_ecosistemicos === 'si') nombres.push('Certificación');
  }
  return nombres.join(', ') || 'N/A';
}

type ConvocatoriaLista = { id: number; titulo: string; estado: string; programas: { clave: string }[] };

export function PublicacionListas() {
  const [filas, setFilas] = useState<Fila[]>([]);
  const [bolsas, setBolsas] = useState<Record<string, number>>(BOLSA);
  const [saldos, setSaldos] = useState<Record<string, number>>(BOLSA);
  const [programa, setPrograma] = useState('CC');
  const [actas, setActas] = useState<Record<string, boolean>>({});
  const [ajustes, setAjustes] = useState<Record<number, string>>({});
  const [convocatorias, setConvocatorias] = useState<ConvocatoriaLista[]>([]);
  const [convocatoriaId, setConvocatoriaId] = useState('');
  const [publicado, setPublicado] = useState('');
  const [yaPublicada, setYaPublicada] = useState(false);
  const [tipo, setTipo] = useState('asignacion_posterior');
  const [motivo, setMotivo] = useState('');
  const [audiencia, setAudiencia] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState('');
  const [cargando, setCargando] = useState(true);

  useEffect(() => {
    setActas(leerJson<Record<string, boolean>>(CLAVE_ACTAS, {}));
    Promise.all([
      apiTramite<Fila[]>('/listas/solicitudes'),
      apiTramite<{ programas: { programa: string; techo: number; queda: number }[] }>('/finanzas/presupuesto?programa=CC'),
    ]).then(([datos, presupuesto]) => {
      setFilas(datos);
      setAjustes(ajustesGuardados(datos));
      const techos = { ...BOLSA };
      const libres = { ...BOLSA };
      presupuesto.programas.forEach((item) => {
        techos[item.programa] = item.techo;
        libres[item.programa] = item.queda;
      });
      setBolsas(techos);
      setSaldos(libres);
    }).catch((causa) => setError(mensaje(causa))).finally(() => setCargando(false));
    apiTramite<ConvocatoriaLista[]>('/convocatorias').then(setConvocatorias).catch(() => setConvocatorias([]));
  }, []);

  const opciones = convocatorias.filter((fila) => fila.estado === 'publicada' && fila.programas.some((item) => item.clave === programa));
  const elegida = opciones.some((fila) => String(fila.id) === convocatoriaId) ? convocatoriaId : (opciones[0] ? String(opciones[0].id) : '');
  const deLaConvocatoria = filas.filter((fila) => String(fila.convocatoria_id ?? '') === elegida);
  const publicada = yaPublicada || deLaConvocatoria.some((fila) => Boolean(fila.resolucion));
  const recorrido = recorrer(programa, deLaConvocatoria, ajustes, bolsas, saldos);
  const beneficiarios = recorrido.ordenadas.filter((item) => item.corte === 'beneficiario');
  const espera = recorrido.ordenadas.filter((item) => item.corte === 'espera' || item.corte === 'sin_cuota');

  useEffect(() => {
    if (!elegida) {
      setYaPublicada(false);
      return;
    }
    apiTramite<{ listas?: { programa: string; vigente?: unknown; beneficiarios?: unknown[] }[] }>(`/convocatorias/${elegida}`)
      .then((dato) => {
        const lista = (dato.listas || []).find((item) => item.programa === programa);
        setYaPublicada(Boolean(lista && (lista.vigente || lista.beneficiarios)));
      })
      .catch(() => setYaPublicada(false));
  }, [elegida, programa]);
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
              <button key={clave} type="button" role="tab" aria-selected={programa === clave} className={programa === clave ? 'technical-tab selected' : 'technical-tab'} onClick={() => setPrograma(clave)}>
                <strong>{CORTO[clave]}</strong>
                <small>{actas[clave] ? 'Acta firmada' : 'Sesión pendiente'}</small>
              </button>
            ))}
          </div>
          {actas[programa] ? (
            <>
              <div className="acciones" style={{ marginTop: 16 }}>
                <button type="button" className="btn btn-outline" onClick={() => {
                  const acta = leerActa(programa);
                  abrirAcuse(programa, acta.sesion, acta.acuerdo, acta.fecha).catch((causa) => setError(causa instanceof Error ? causa.message : 'El acuse no se pudo abrir.'));
                }}>Acuse de asistencia y votación</button>
              </div>
              <section className="bloque">
                <div className="consulta-cabecera">
                  <div>
                    <h2>Beneficiarios de {PROGRAMAS[programa]}</h2>
                    <p className="nota">Delegación, folio, municipio, modalidad, superficie asignada, monto y subtotal.</p>
                  </div>
                  <span className="estado">{pesos(recorrido.bolsa)} bolsa del ejercicio</span>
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
                                <td>{modalidadDe(item.fila)}</td>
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
                          <td>{porqueEspera(item)}</td>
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
                      {recorrido.noFactibles.map((item) => (
                        <tr key={item.fila.id}>
                          <td>{item.fila.folio || 'Sin folio'}</td>
                          <td>{item.fila.municipio || '—'}</td>
                          <td><span className="estado no">{item.motivo}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {recorrido.noFactibles.length === 0 ? <p className="nota" style={{ padding: 16 }}>No hay solicitudes no factibles en esta convocatoria.</p> : null}
                </div>
              </section>
              <section className="bloque">
                <h2>Convocatoria</h2>
                <p className="nota">{publicada ? 'Ya hay una lista de este programa. Esta sesión no repite la primera: elige asignación posterior, reasignación o corrección, y un acuerdo distinto. Si el acta es la de la lista anterior, abre otra sesión.' : 'Las tres listas de este programa quedan en la convocatoria publicada. Quien solicitó lee el resultado en Avisos. Quien no cambia de lugar en una lista posterior conserva su resolución.'}</p>
                {opciones.length === 0 ? <p className="nota">Este programa no tiene una convocatoria publicada.</p> : (
                  <>
                    <label className="campo">Convocatoria
                      <select value={elegida} onChange={(evento) => { setConvocatoriaId(evento.target.value); setPublicado(''); }}>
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
                    {publicada && tipo === 'reasignacion' && (programa === 'RHF' || programa === 'MFS') ? <label className="opcion"><input type="checkbox" checked={audiencia} onChange={(evento) => setAudiencia(evento.target.checked)} />En el expediente consta la garantía de audiencia.</label> : null}
                    <button type="button" className="btn btn-primary" style={{ marginTop: 12 }} disabled={ocupado || !elegida} onClick={() => {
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
                        .then(() => setPublicado(opciones.find((fila) => String(fila.id) === elegida)?.titulo || 'la convocatoria'))
                        .catch((causa) => setError(mensaje(causa)))
                        .finally(() => setOcupado(false));
                    }}>{ocupado ? 'Publicando...' : publicada ? 'Publicar la lista de esta sesión' : 'Publicar en la convocatoria'}</button>
                    {publicado ? <p className="nota">Las listas quedaron en <Link to={`/tramite/convocatorias/${elegida}`}>{publicado}</Link>. Quien cambió de lugar lee el aviso nuevo. La lista anterior sigue en la convocatoria.</p> : null}
                    {recorrido.pendientes ? <p className="nota">Las solicitudes que todavía no tienen los dos dictámenes no entran a esta publicación.</p> : null}
                  </>
                )}
              </section>
            </>
          ) : <p className="nota">La sesión de {CORTO[programa]} no tiene acta firmada. La publicación de beneficiarios, espera y no factibles aparece cuando el comité firma esa lista.</p>}
        </>
      )}
    </>
  );
}

