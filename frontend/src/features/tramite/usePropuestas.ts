import { useEffect, useRef, useState } from 'react';
import { apiTramite } from './cliente';
import { comprobarPropuestas, type Propuestas } from './propuestas';

type DatosConvocatoria = { listas?: { programa: string; vigente?: unknown; beneficiarios?: unknown[] }[] };
type Consulta = {
  seleccion?: string;
  revision: number;
  propuestas?: Propuestas;
  convocatoria?: DatosConvocatoria;
  error?: string;
};

export function mensaje(error: unknown) {
  return error instanceof Error ? error.message : 'No se pudo completar la operación';
}

// Sin selección se consulta el ejercicio. La cadena vacía indica que aún no hay convocatoria.
export function usePropuestas(seleccion?: string) {
  const [revision, setRevision] = useState(0);
  const ultima = useRef(0);
  const [consulta, setConsulta] = useState<Consulta>();
  useEffect(() => {
    if (seleccion === '') return;
    const controlador = new AbortController();
    const { signal } = controlador;
    const filtro = seleccion ? `?convocatoria_id=${encodeURIComponent(seleccion)}` : '';
    Promise.all([
      apiTramite<Propuestas>(`/listas/propuesta${filtro}`, { signal }).then(comprobarPropuestas),
      seleccion ? apiTramite<DatosConvocatoria>(`/convocatorias/${seleccion}`, { signal }) : undefined,
    ]).then(([propuestas, convocatoria]) => {
      if (!signal.aborted) setConsulta({ seleccion, revision, propuestas, convocatoria });
    }).catch((causa) => {
      if (!signal.aborted) setConsulta({ seleccion, revision, error: mensaje(causa) });
    });
    return () => controlador.abort();
  }, [seleccion, revision]);

  const actual = consulta?.seleccion === seleccion ? consulta : undefined;
  return {
    propuestas: actual?.propuestas,
    listas: actual?.convocatoria?.listas ?? [],
    error: actual?.error,
    cargando: seleccion !== '' && actual?.revision !== revision,
    recibida: actual?.revision ?? -1,
    actualizar: () => {
      const siguiente = ++ultima.current;
      setRevision(siguiente);
      return siguiente;
    },
  };
}

// Los PUT de una edición se envían en orden. Un resultado anterior nunca borra el texto más reciente.
type Edicion = { valor: string; revision?: number; error?: string };

export function useAjustes(actualizar: () => number, recibida: number) {
  const [ediciones, setEdiciones] = useState<Record<number, Edicion>>({});
  const esperas = useRef(new Map<number, number>());
  const cola = useRef(Promise.resolve());

  useEffect(() => {
    const activas = esperas.current;
    return () => {
      activas.forEach((temporizador) => window.clearTimeout(temporizador));
      activas.clear();
    };
  }, []);

  function ajustar(id: number, valor: string) {
    setEdiciones((previas) => ({ ...previas, [id]: { valor } }));
    window.clearTimeout(esperas.current.get(id));
    const guardar = window.setTimeout(() => {
      cola.current = cola.current.then(async () => {
        if (esperas.current.get(id) !== guardar) return;
        try {
          await apiTramite(`/listas/solicitudes/${id}/superficie`, {
            method: 'PUT', body: JSON.stringify({ superficie: valor }),
          });
          if (esperas.current.get(id) !== guardar) return;
          esperas.current.delete(id);
          const revision = actualizar();
          setEdiciones((previas) => ({ ...previas, [id]: { valor, revision } }));
        } catch (causa) {
          if (esperas.current.get(id) !== guardar) return;
          const error = mensaje(causa);
          setEdiciones((previas) => ({ ...previas, [id]: { valor, error } }));
        }
      });
    }, 400);
    esperas.current.set(id, guardar);
  }

  const pendientes = Object.entries(ediciones).filter(([, item]) => item.revision == null || item.revision > recibida);
  const ajustes = Object.fromEntries(pendientes.map(([id, item]) => [id, item.valor]));
  return { ajustes, ajustar, pendientes: pendientes.length > 0, error: pendientes.find(([, item]) => item.error)?.[1].error };
}
