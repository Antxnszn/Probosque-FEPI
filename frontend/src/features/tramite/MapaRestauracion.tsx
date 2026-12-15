import { useEffect, useRef } from 'react';
import L from 'leaflet';
import { contornosMunicipio } from './contornosMunicipio';
import { hectareasDe, type Vertice } from './restauracionGeometria';

type Props = {
  limite: Vertice[];
  cerrados: Vertice[][];
  activo: Vertice[];
  municipio?: string;
  onPunto: (punto: Vertice) => void;
  onCerrar: () => void;
};

function limites(capa: L.Layer | null) {
  if (capa && 'getBounds' in capa) return (capa as L.Polygon).getBounds();
  return null;
}

function cercaDelInicio(vista: L.Map, puntos: Vertice[], clic: L.LatLng) {
  if (puntos.length < 3) return false;
  const primero = vista.latLngToContainerPoint([puntos[0].lat, puntos[0].lng]);
  const actual = vista.latLngToContainerPoint(clic);
  return Math.hypot(primero.x - actual.x, primero.y - actual.y) <= 28;
}

export function MapaRestauracion({ limite, cerrados, activo, municipio = '', onPunto, onCerrar }: Props) {
  const nodo = useRef<HTMLDivElement>(null);
  const mapa = useRef<L.Map | null>(null);
  const capas = useRef<L.Layer[]>([]);
  const encuadre = useRef('');
  const alPunto = useRef(onPunto);
  const alCerrar = useRef(onCerrar);
  const trazando = useRef(activo);
  alPunto.current = onPunto;
  alCerrar.current = onCerrar;
  trazando.current = activo;

  useEffect(() => {
    if (!nodo.current || mapa.current) return;
    const creado = L.map(nodo.current).setView([19.35, -99.65], 8);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap',
    }).addTo(creado);
    const pane = creado.createPane('municipio');
    pane.style.zIndex = '350';
    pane.style.pointerEvents = 'none';
    creado.on('click', (evento: L.LeafletMouseEvent) => {
      if (mapa.current && cercaDelInicio(mapa.current, trazando.current, evento.latlng)) {
        alCerrar.current();
        return;
      }
      alPunto.current({ lat: evento.latlng.lat, lng: evento.latlng.lng });
    });
    mapa.current = creado;
    const observador = new ResizeObserver(() => mapa.current?.invalidateSize());
    observador.observe(creado.getContainer());
    return () => {
      observador.disconnect();
      creado.remove();
      mapa.current = null;
    };
  }, []);

  useEffect(() => {
    const vista = mapa.current;
    if (!vista) return;
    capas.current.forEach((capa) => capa.remove());
    capas.current = [];
    const anillos = contornosMunicipio[municipio] || [];
    const estiloMunicipio: L.PolylineOptions = {
      pane: 'municipio', color: '#6e8496', weight: 1.5, fillColor: '#8ea3b3', fillOpacity: 0.12, interactive: false,
    };
    anillos.forEach((anillo) => {
      const capa = L.polygon(anillo, estiloMunicipio).addTo(vista);
      capas.current.push(capa);
    });
    const borde = limite.map((punto) => [punto.lat, punto.lng] as [number, number]);
    let predio: L.Polygon | null = null;
    if (borde.length >= 3) {
      predio = L.polygon(borde, { color: '#1f4d34', weight: 3, fillColor: '#2f6b45', fillOpacity: 0.12, interactive: false }).addTo(vista);
      capas.current.push(predio);
    }
    cerrados.forEach((anillo, indice) => {
      const puntos = anillo.map((punto) => [punto.lat, punto.lng] as [number, number]);
      if (puntos.length < 3) return;
      const hectareas = hectareasDe(anillo);
      const capa = L.polygon(puntos, { color: '#9a5416', weight: 2, fillColor: '#d0893a', fillOpacity: 0.55, interactive: false }).addTo(vista);
      capa.bindTooltip(`Polígono ${indice + 1}: ${hectareas ?? 0} ha`, { permanent: true, direction: 'center', className: 'etiqueta-poligono' });
      capas.current.push(capa);
    });
    const abiertos = activo.map((punto) => [punto.lat, punto.lng] as [number, number]);
    if (abiertos.length >= 2) {
      capas.current.push(L.polyline(abiertos, { color: '#9a3412', weight: 2, interactive: false }).addTo(vista));
    }
    if (abiertos.length >= 3) {
      capas.current.push(L.polyline([abiertos[abiertos.length - 1], abiertos[0]], { color: '#1f4d34', weight: 2, dashArray: '6 4', interactive: false }).addTo(vista));
    }
    abiertos.forEach((punto, indice) => {
      const esInicio = indice === 0 && abiertos.length >= 3;
      const marca = L.circleMarker(punto, {
        radius: esInicio ? 9 : 4,
        color: esInicio ? '#1f4d34' : '#9a3412',
        weight: 2,
        fillColor: esInicio ? '#d9f99d' : '#fff7ed',
        fillOpacity: 1,
        interactive: esInicio,
      }).addTo(vista);
      if (esInicio) {
        marca.on('click', (evento) => {
          L.DomEvent.stopPropagation(evento.originalEvent);
          alCerrar.current();
        });
      }
      capas.current.push(marca);
    });
    const clave = borde.map((punto) => punto.join(',')).join(';');
    if (clave === encuadre.current || !predio) return;
    encuadre.current = clave;
    const marco = limites(predio);
    if (!marco?.isValid()) return;
    requestAnimationFrame(() => {
      mapa.current?.invalidateSize();
      mapa.current?.fitBounds(marco, { padding: [24, 24] });
    });
  }, [limite, cerrados, activo, municipio]);

  return <div ref={nodo} className="mapa" />;
}
