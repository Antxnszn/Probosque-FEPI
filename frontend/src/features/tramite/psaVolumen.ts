const FORMACIONES = ['templado', 'tropical', 'semiarida'] as const;

export type LecturaVolumen = { hectareas: string; lamina: string; volumen: string };

function numeroDe(valor: string | undefined) {
  const limpio = (valor || '').trim().replace(',', '.');
  if (!limpio) return null;
  const numero = Number(limpio);
  return Number.isFinite(numero) ? numero : Number.NaN;
}

function texto(numero: number) {
  return numero.toLocaleString('es-MX', { maximumFractionDigits: 2 });
}

function formacionesDe(medicion: Record<string, string>) {
  return (medicion.psa_formaciones || '').split(',').map((valor) => valor.trim()).filter((valor) => FORMACIONES.includes(valor as typeof FORMACIONES[number]));
}

export function mensajeVisitaPsahem(medicion: Record<string, string>) {
  const formaciones = formacionesDe(medicion);
  if (!formaciones.length) return 'Marca al menos una formación forestal y anota su cobertura.';
  for (const formacion of formaciones) {
    const cobertura = numeroDe(medicion[`psa_${formacion}_cobertura`]);
    if (cobertura == null || Number.isNaN(cobertura) || cobertura < 0 || cobertura > 100) {
      return 'La cobertura de cada formación tiene que ser un porcentaje de 0 a 100.';
    }
  }
  const alta = numeroDe(medicion.cuenca_alta);
  const media = numeroDe(medicion.cuenca_media);
  if (alta == null || media == null || Number.isNaN(alta) || Number.isNaN(media)) {
    return 'Indica la cuenca alta y la cuenca media o baja.';
  }
  if (alta < 0 || alta > 100 || media < 0 || media > 100) {
    return 'Cada parte de la cuenca tiene que ser un porcentaje de 0 a 100.';
  }
  if (alta + media > 100 + 0.00005) return 'La cuenca alta y la cuenca media o baja no pueden sumar más de 100 %.';
  const lluvia = numeroDe(medicion.lluvia);
  const infiltracion = numeroDe(medicion.infiltracion);
  const pendiente = numeroDe(medicion.pendiente);
  if (lluvia == null || Number.isNaN(lluvia) || lluvia < 0) return 'La lluvia tiene que ser un número de 0 en adelante.';
  if (infiltracion == null || Number.isNaN(infiltracion) || infiltracion < 0) return 'La infiltración tiene que ser un número de 0 en adelante.';
  if (pendiente == null || Number.isNaN(pendiente) || pendiente < 0 || pendiente > 100) return 'La pendiente tiene que ser un porcentaje de 0 a 100.';
  if (medicion.incendio !== 'si' && medicion.incendio !== 'no') return 'Indica si hubo incendio esta temporada o la anterior.';
  if (medicion.tala !== 'si' && medicion.tala !== 'no') return 'Indica si hay tala clandestina.';
  if (medicion.plagas !== 'si' && medicion.plagas !== 'no') return 'Indica si hay plagas o enfermedades.';
  if (medicion.cambio_suelo !== 'si' && medicion.cambio_suelo !== 'no') return 'Indica si hubo cambio de uso de suelo forestal.';
  if (!['permanente', 'intermitente', 'ninguno'].includes(medicion.clase_agua || '')) return 'Indica si hay corriente o cuerpo de agua.';
  return '';
}

export function lecturaVolumenPsa(superficie: string | undefined, medicion: Record<string, string>): LecturaVolumen | null {
  const area = numeroDe(superficie);
  const cuenca = numeroDe(medicion.cuenca_alta);
  const lluvia = numeroDe(medicion.lluvia);
  const suelo = numeroDe(medicion.infiltracion);
  const slope = numeroDe(medicion.pendiente);
  const media = numeroDe(medicion.cuenca_media);
  if ([area, cuenca, lluvia, suelo, slope].some((valor) => valor == null || Number.isNaN(valor))) return null;
  if (area! <= 0 || cuenca! <= 0 || lluvia! < 0 || suelo! < 0 || slope! < 0 || slope! > 100) return null;
  if (media != null && !Number.isNaN(media) && cuenca! + media > 100 + 0.00005) return null;
  const hectareas = area! * cuenca! / 100;
  const lamina = Math.min(lluvia! * (1 - slope! / 100), suelo!);
  if (hectareas <= 0 || lamina < 0) return null;
  return {
    hectareas: `${texto(hectareas)} ha`,
    lamina: `${texto(lamina)} mm`,
    volumen: `${texto(hectareas * 10 * lamina)} m³`,
  };
}
