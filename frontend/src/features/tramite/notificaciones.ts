import { apiTramite, type CuentaTramite } from './cliente';

type Registro = {
  id: number;
  estado?: string;
  modificado_en?: string | null;
  momento?: string | null;
  folio?: string;
  correccion?: string;
  fecha_limite_subsanacion?: string | null;
  dictamen_juridico?: string;
  dictamen_tecnico?: string;
  resolucion?: { resultado?: string; documento_id?: number } | null;
  contrato?: { formalizado?: boolean; documento_id?: number; compromisos?: { id: number; marcado: boolean }[] } | null;
  entregas?: { id: number; confirmada?: boolean }[];
  verificacion?: { clave: string; documento_id: number | null }[];
  informe?: { marca?: string; correccion?: string; archivos?: { clave: string; titulo: string; documento_id: number | null }[] };
  cierre?: { tipo?: string };
  quejas?: { id: number; respuesta?: string }[];
  programa?: string;
  beneficiario?: number;
  lista_espera?: number;
  fuera?: number;
  respuesta?: string;
  archivos?: { id: number }[];
};

type Fuente = { id: string; ruta: string; firma: (filas: Registro[]) => string };

function ordenar(filas: Registro[]) {
  return [...filas].sort((a, b) => a.id - b.id);
}

export function firmaLista(filas: Registro[]) {
  return ordenar(filas).map((fila) => [
    fila.id,
    fila.estado || '',
    fila.modificado_en || fila.momento || '',
    fila.dictamen_juridico || '',
    fila.dictamen_tecnico || '',
    fila.resolucion?.resultado || '',
    fila.contrato?.formalizado ? '1' : '0',
    (fila.contrato?.compromisos || []).map((item) => `${item.id}${item.marcado ? 's' : 'n'}`).join(','),
    (fila.entregas || []).map((item) => `${item.id}${item.confirmada ? 'c' : 'p'}`).join(','),
    (fila.verificacion || []).map((item) => item.documento_id || 0).join(','),
    fila.informe?.marca || '',
    fila.informe?.correccion || '',
    fila.cierre?.tipo || '',
    (fila.informe?.archivos || []).map((item) => item.documento_id || 0).join(','),
  ].join(':')).join('|');
}

export function firmaExpediente(filas: Registro[]) {
  return ordenar(filas).map((fila) => `${firmaLista([fila])}:${(fila.archivos || []).map((item) => item.id).join(',')}`).join('|');
}

export function firmaAvisos(filas: Registro[]) {
  return ordenar(filas).flatMap((fila) => {
    const eventos: string[] = [];
    if (fila.estado === 'recibida' || fila.estado === 'subsanacion') {
      eventos.push(`rec:${fila.estado}:${fila.folio || ''}:${fila.correccion || ''}:${fila.fecha_limite_subsanacion || ''}`);
    }
    if (fila.dictamen_juridico === 'procedente' || fila.dictamen_juridico === 'no_procedente') eventos.push(`jur:${fila.dictamen_juridico}`);
    if (fila.resolucion?.resultado) eventos.push(`res:${fila.resolucion.resultado}:${fila.resolucion.documento_id || 0}`);
    if (fila.contrato?.formalizado) eventos.push(`con:${fila.contrato.documento_id || 0}`);
    if ((fila.entregas || []).length) eventos.push(`ent:${(fila.entregas || []).map((item) => `${item.id}${item.confirmada ? 'c' : 'p'}`).join(',')}`);
    if (fila.cierre?.tipo) eventos.push(`cie:${fila.cierre.tipo}`);
    for (const queja of fila.quejas || []) eventos.push(`que:${queja.id}:${queja.respuesta || ''}`);
    return eventos.length ? [`${fila.id}|${eventos.join('|')}`] : [];
  }).join('\n');
}

function fuentesDe(cuenta: CuentaTramite): Fuente[] {
  if (cuenta.clase === 'solicitante') {
    return [
      { id: 'expediente', ruta: '/solicitudes', firma: firmaExpediente },
      { id: 'avisos', ruta: '/solicitudes', firma: firmaAvisos },
    ];
  }
  if (cuenta.puesto === 'delegacion') {
    return [
      { id: 'bandeja', ruta: '/solicitudes', firma: firmaLista },
      { id: 'pedidos', ruta: '/delegacion/pedidos', firma: firmaLista },
      { id: 'periodo', ruta: '/delegacion/seguimiento', firma: firmaLista },
    ];
  }
  if (cuenta.puesto === 'area_tecnica') {
    return [
      { id: 'bandeja', ruta: '/solicitudes', firma: firmaLista },
      { id: 'pedidos', ruta: '/tecnica/pedidos', firma: firmaLista },
    ];
  }
  if (cuenta.puesto === 'unidad_juridica') {
    return [{ id: 'bandeja', ruta: '/solicitudes', firma: firmaLista }];
  }
  if (cuenta.puesto === 'comite') return [{ id: 'bandeja', ruta: '/comite/solicitudes', firma: firmaLista }];
  if (cuenta.puesto === 'seguimiento') return [{ id: 'expedientes', ruta: '/seguimiento/solicitudes', firma: firmaLista }];
  if (cuenta.puesto === 'administracion_finanzas') {
    return [
      { id: 'contratos', ruta: '/finanzas/solicitudes', firma: firmaLista },
      { id: 'pedidos', ruta: '/finanzas/pedidos', firma: firmaLista },
    ];
  }
  if (cuenta.puesto === 'fiduciaria') return [{ id: 'pedidos', ruta: '/fiduciaria/pedidos', firma: firmaLista }];
  if (cuenta.puesto === 'gestion_documental') return [{ id: 'expedientes', ruta: '/archivo/solicitudes', firma: firmaCierres }];
  if (cuenta.puesto === 'uippe') {
    return [
      { id: 'expedientes', ruta: '/archivo/solicitudes', firma: firmaCierres },
      { id: 'indicadores', ruta: '/indicadores', firma: firmaIndicadores },
    ];
  }
  if (cuenta.puesto === 'organo_control') return [{ id: 'quejas', ruta: '/quejas', firma: firmaQuejas }];
  return [];
}

function firmaCierres(filas: Registro[]) {
  return ordenar(filas).map((fila) => `${fila.id}:${fila.cierre?.tipo || ''}`).join('|');
}

function firmaIndicadores(filas: Registro[]) {
  return filas.map((fila) => `${fila.programa || ''}:${fila.beneficiario || 0}:${fila.lista_espera || 0}:${fila.fuera || 0}`).join('|');
}

function firmaQuejas(filas: Registro[]) {
  return ordenar(filas).map((fila) => `${fila.id}:${fila.respuesta || ''}`).join('|');
}

function claveVisto(cuentaId: number, menuId: string) {
  return `fepi_visto_${cuentaId}_${menuId}`;
}

function hayNuevo(cuentaId: number, menuId: string, firma: string, abierto: boolean) {
  const clave = claveVisto(cuentaId, menuId);
  if (abierto) {
    localStorage.setItem(clave, firma);
    return false;
  }
  if (!firma) return false;
  const visto = localStorage.getItem(clave);
  return visto === null || visto !== firma;
}

export async function marcasMenu(cuenta: CuentaTramite, menuActivo: string) {
  const fuentes = fuentesDe(cuenta);
  const cache = new Map<string, Promise<Registro[] | null>>();
  const marcas: Record<string, boolean> = {};
  await Promise.all(fuentes.map(async (fuente) => {
    let pedido = cache.get(fuente.ruta);
    if (!pedido) {
      pedido = apiTramite<Registro[]>(fuente.ruta).then((filas) => (Array.isArray(filas) ? filas : [])).catch(() => null);
      cache.set(fuente.ruta, pedido);
    }
    const filas = await pedido;
    if (filas === null) {
      marcas[fuente.id] = false;
      return;
    }
    marcas[fuente.id] = hayNuevo(cuenta.id, fuente.id, fuente.firma(filas), menuActivo === fuente.id);
  }));
  return marcas;
}
