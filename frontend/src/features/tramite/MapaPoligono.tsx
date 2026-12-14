import { useEffect, useRef } from 'react';
import L from 'leaflet';
import { contornosMunicipio } from './contornosMunicipio';

type Vertice = { lat: number; lng: number };

type Props = {
  vertices: Vertice[];
  onChange?: (vertices: Vertice[]) => void;
  className?: string;
  lectura?: boolean;
  municipio?: string;
};

function limites(capa: L.Layer | null) {
  if (capa && 'getBounds' in capa) return (capa as L.Polygon).getBounds();
  return null;
}

export function MapaPoligono({ vertices, onChange, className, lectura = false, municipio = '' }: Props) {
  const nodo = useRef<HTMLDivElement>(null);
  const mapa = useRef<L.Map | null>(null);
  const dibujo = useRef<L.Layer | null>(null);
  const fondo = useRef<L.Layer | null>(null);
  const actuales = useRef(vertices);
  const alCambiar = useRef(onChange);
  const anteriores = useRef<Vertice[]>([]);
  actuales.current = vertices;
  alCambiar.current = onChange;

  const soloLectura = useRef(lectura);
  soloLectura.current = lectura;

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
      if (soloLectura.current) return;
      alCambiar.current?.([...actuales.current, { lat: evento.latlng.lat, lng: evento.latlng.lng }]);
    });
    mapa.current = creado;
    const observador = new ResizeObserver(() => {
      const elemento = nodo.current;
      const vista = mapa.current;
      if (!elemento || !vista) return;
      const ancho = elemento.clientWidth;
      const alto = elemento.clientHeight;
      if (ancho < 40 || alto < 40) return;
      const medido = vista.getSize();
      if (Math.abs(medido.x - ancho) < 2 && Math.abs(medido.y - alto) < 2) return;
      vista.invalidateSize();
      const zona = limites(fondo.current);
      const predio = limites(dibujo.current);
      let encuadre = zona?.isValid() ? zona : null;
      if (soloLectura.current && encuadre && predio?.isValid() && !encuadre.contains(predio)) encuadre = encuadre.extend(predio);
      else if (!encuadre && predio?.isValid()) encuadre = predio;
      if (encuadre?.isValid()) vista.fitBounds(encuadre, { padding: [16, 16] });
    });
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
    if (dibujo.current) {
      dibujo.current.remove();
      dibujo.current = null;
    }
    if (fondo.current) {
      fondo.current.remove();
      fondo.current = null;
    }
    const puntos = vertices.map((vertice) => [vertice.lat, vertice.lng] as [number, number]);
    const previo = anteriores.current;
    const unPuntoMas = vertices.length === previo.length + 1
      && vertices.slice(0, -1).every((punto, indice) => punto.lat === previo[indice]?.lat && punto.lng === previo[indice]?.lng);
    anteriores.current = vertices;
    const anillos = contornosMunicipio[municipio] || [];
    const estilo: L.PolylineOptions = {
      pane: 'municipio',
      color: '#6e8496',
      weight: 1.5,
      fillColor: '#8ea3b3',
      fillOpacity: 0.15,
      interactive: false,
    };
    if (anillos.length === 1) {
      fondo.current = L.polygon(anillos[0], estilo).addTo(vista);
    } else if (anillos.length > 1) {
      fondo.current = L.featureGroup(anillos.map((anillo) => L.polygon(anillo, estilo))).addTo(vista);
    }
    if (puntos.length >= 3) {
      dibujo.current = L.polygon(puntos, { color: '#2f6b45', weight: 2, fillOpacity: 0.35 }).addTo(vista);
    } else if (puntos.length > 0) {
      dibujo.current = L.polyline(puntos, { color: '#355044', weight: 2 }).addTo(vista);
    }
    if (unPuntoMas) return;
    const zona = limites(fondo.current);
    const predio = puntos.length >= 3 ? limites(dibujo.current) : null;
    let encuadre = zona;
    if (soloLectura.current && zona && predio && !zona.contains(predio)) encuadre = zona.extend(predio);
    else if (!zona) encuadre = predio;
    if (!encuadre?.isValid()) return;
    const marco = encuadre;
    requestAnimationFrame(() => {
      mapa.current?.invalidateSize();
      mapa.current?.fitBounds(marco, { padding: [16, 16] });
    });
  }, [vertices, municipio]);

  return <div ref={nodo} className={className || 'h-80 w-full overflow-hidden rounded-[28px]'} />;
}
