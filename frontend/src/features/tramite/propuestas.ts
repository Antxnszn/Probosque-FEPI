// Adaptador de lectura y publicación. Las decisiones pertenecen a los servicios del trámite.
export const ORDEN = ['CC', 'PSA', 'RHF', 'PS', 'MFS'] as const;

type Fila = {
  id: number;
  folio: string;
  nombre_predio: string;
  municipio: string;
  delegacion: string;
};

export type Asiento = { id: string; nombre: string };
export type ComitePrograma = {
  votos: Asiento[];
  voz: Asiento[];
  reglamento: boolean;
  audiencia: boolean;
  quorum: number;
  obligatorios: string[];
  organo: string;
};

export type Corte = 'beneficiario' | 'espera' | 'sin_cuota';
export type Cerrada = {
  fila: Fila;
  hectareas: number | null;
  ajuste: string | null;
  monto: number | null;
  modalidad: string;
  detalle: string;
  factores: string;
  puntaje: number | null;
  corte: Corte;
  motivo_espera: string;
};

export type Recorrido = {
  ordenadas: Cerrada[];
  no_factibles: { fila: Fila; motivo: string }[];
  pendientes: number;
  publicada: boolean;
  bolsa: number;
  queda: number;
  comite: ComitePrograma;
};

export type Propuestas = Record<string, Recorrido>;

export function comprobarPropuestas(datos: Propuestas) {
  for (const clave of ORDEN) {
    const lista = datos?.[clave];
    if (!lista?.comite || !Array.isArray(lista.ordenadas) || !Array.isArray(lista.no_factibles)
      || !Number.isFinite(lista.bolsa) || !Number.isFinite(lista.queda)) {
      throw new Error('No se recibió una propuesta completa para todos los programas.');
    }
  }
  return datos;
}

export function renglonesPublicados(recorrido: Recorrido) {
  const beneficiarios = recorrido.ordenadas.filter((item) => item.corte === 'beneficiario');
  const espera = recorrido.ordenadas.map((item, indice) => ({ item, lugar: indice + 1 }))
    .filter(({ item }) => item.corte !== 'beneficiario');
  return [
    ...beneficiarios.map((item) => ({
      solicitud_id: item.fila.id,
      corte: 'beneficiario',
      modalidad: item.modalidad,
      superficie: item.hectareas == null ? null : String(item.hectareas),
      monto: item.monto == null ? null : String(item.monto),
      motivo: '',
      lugar: null,
    })),
    ...espera.map(({ item, lugar }) => ({
      solicitud_id: item.fila.id,
      corte: 'espera',
      modalidad: item.modalidad,
      superficie: item.hectareas == null ? null : String(item.hectareas),
      monto: item.monto == null ? null : String(item.monto),
      motivo: item.motivo_espera,
      lugar,
    })),
    ...recorrido.no_factibles.map((item) => ({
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
