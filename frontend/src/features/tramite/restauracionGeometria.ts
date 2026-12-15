export type Vertice = { lat: number; lng: number };

export function hectareasDe(vertices: Vertice[]) {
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

function orientacion(a: Vertice, b: Vertice, c: Vertice) {
  return (b.lng - a.lng) * (c.lat - a.lat) - (b.lat - a.lat) * (c.lng - a.lng);
}

function enSegmento(punto: Vertice, a: Vertice, b: Vertice) {
  if (Math.abs(orientacion(a, b, punto)) > 1e-9) return false;
  return punto.lng >= Math.min(a.lng, b.lng) - 1e-9 && punto.lng <= Math.max(a.lng, b.lng) + 1e-9
    && punto.lat >= Math.min(a.lat, b.lat) - 1e-9 && punto.lat <= Math.max(a.lat, b.lat) + 1e-9;
}

export function puntoDentro(punto: Vertice, anillo: Vertice[]) {
  if (anillo.length < 3) return false;
  for (let indice = 0; indice < anillo.length; indice += 1) {
    if (enSegmento(punto, anillo[indice], anillo[(indice + 1) % anillo.length])) return true;
  }
  let dentro = false;
  let anterior = anillo[anillo.length - 1];
  anillo.forEach((actual) => {
    if ((actual.lat > punto.lat) !== (anterior.lat > punto.lat)) {
      const cruce = ((anterior.lng - actual.lng) * (punto.lat - actual.lat)) / (anterior.lat - actual.lat) + actual.lng;
      if (punto.lng < cruce) dentro = !dentro;
    }
    anterior = actual;
  });
  return dentro;
}

function segmentoDentro(origen: Vertice, destino: Vertice, anillo: Vertice[]) {
  if (!puntoDentro(origen, anillo) || !puntoDentro(destino, anillo)) return false;
  for (let indice = 0; indice < anillo.length; indice += 1) {
    const a = anillo[indice];
    const b = anillo[(indice + 1) % anillo.length];
    const o1 = orientacion(origen, destino, a);
    const o2 = orientacion(origen, destino, b);
    const o3 = orientacion(a, b, origen);
    const o4 = orientacion(a, b, destino);
    if (o1 === 0 || o2 === 0 || o3 === 0 || o4 === 0) continue;
    if ((o1 > 0) !== (o2 > 0) && (o3 > 0) !== (o4 > 0)) return false;
  }
  for (let paso = 1; paso < 8; paso += 1) {
    const parte = paso / 8;
    const muestra = { lng: origen.lng + (destino.lng - origen.lng) * parte, lat: origen.lat + (destino.lat - origen.lat) * parte };
    if (!puntoDentro(muestra, anillo)) return false;
  }
  return true;
}

export function cabeEnPredio(limite: Vertice[], puntos: Vertice[]) {
  if (limite.length < 3) return false;
  if (puntos.some((punto) => !puntoDentro(punto, limite))) return false;
  for (let indice = 0; indice < puntos.length - 1; indice += 1) {
    if (!segmentoDentro(puntos[indice], puntos[indice + 1], limite)) return false;
  }
  if (puntos.length >= 3 && !segmentoDentro(puntos[puntos.length - 1], puntos[0], limite)) return false;
  return true;
}

export function leerAnillos(texto: string | undefined): Vertice[][] {
  if (!texto?.trim()) return [];
  try {
    const valor = JSON.parse(texto);
    if (!Array.isArray(valor)) return [];
    return valor.filter((anillo) => Array.isArray(anillo)).map((anillo) => anillo.filter(esVertice));
  } catch {
    return [];
  }
}

export function leerAnillo(texto: string | undefined): Vertice[] {
  if (!texto?.trim()) return [];
  try {
    const valor = JSON.parse(texto);
    return Array.isArray(valor) ? valor.filter(esVertice) : [];
  } catch {
    return [];
  }
}

function esVertice(valor: unknown): valor is Vertice {
  if (!valor || typeof valor !== 'object') return false;
  const punto = valor as Vertice;
  return Number.isFinite(punto.lat) && Number.isFinite(punto.lng);
}
