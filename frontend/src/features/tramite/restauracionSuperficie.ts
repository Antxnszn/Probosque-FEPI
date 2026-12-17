const CONCEPTOS: { clave: string; nombre: string }[] = [
  { clave: 'modalidad_uno', nombre: 'La modalidad uno' },
  { clave: 'modalidad_dos', nombre: 'La modalidad dos' },
  { clave: 'bosques_agua', nombre: 'Bosques de Agua' },
  { clave: 'preservacion_2023', nombre: 'La preservación 2023' },
  { clave: 'preservacion_2024', nombre: 'La preservación 2024' },
  { clave: 'preservacion_2025', nombre: 'La preservación 2025' },
];

const HOLGURA = 0.00005;

function numeroDe(valor: string) {
  const limpio = valor.trim().replace(',', '.');
  if (!limpio) return null;
  const numero = Number(limpio);
  return Number.isFinite(numero) ? numero : Number.NaN;
}

function textoHa(valor: number) {
  return String(Math.round(valor * 10000) / 10000);
}

export function mensajeConceptosRestauracion(valores: Record<string, string>) {
  const totalTexto = (valores.superficie_total || '').trim();
  const capturados = CONCEPTOS.filter((concepto) => (valores[concepto.clave] || '').trim());
  if (!totalTexto && capturados.length === 0) return '';
  const total = numeroDe(totalTexto);
  if (total == null || total < 0) return 'La superficie a incorporar tiene que ser un número de 0 en adelante.';
  let suma = 0;
  for (const concepto of capturados) {
    const numero = numeroDe(valores[concepto.clave] || '');
    if (numero == null || numero < 0) return `${concepto.nombre} tiene que ser un número de 0 en adelante.`;
    if (numero > total + HOLGURA) return `${concepto.nombre} no puede ser mayor que la superficie a incorporar, de ${textoHa(total)} ha.`;
    suma += numero;
  }
  if (capturados.length > 0 && suma <= HOLGURA) return 'Indica las hectáreas de al menos un concepto.';
  if (suma > total + HOLGURA) {
    return `Esos conceptos suman ${textoHa(suma)} ha. No pueden pasar de la superficie a incorporar, de ${textoHa(total)} ha. Cada hectárea entra en un solo concepto.`;
  }
  return '';
}

export function clavesFueraDeRestauracion(valores: Record<string, string>) {
  const fuera = new Set<string>();
  const total = numeroDe((valores.superficie_total || '').trim());
  if (total == null || total < 0) return fuera;
  let suma = 0;
  const positivos: string[] = [];
  CONCEPTOS.forEach((concepto) => {
    const texto = (valores[concepto.clave] || '').trim();
    if (!texto) return;
    const numero = numeroDe(texto);
    if (numero == null || numero < 0 || numero > total + HOLGURA) {
      fuera.add(concepto.clave);
      return;
    }
    suma += numero;
    if (numero > HOLGURA) positivos.push(concepto.clave);
  });
  if (suma > total + HOLGURA) positivos.forEach((clave) => fuera.add(clave));
  return fuera;
}
