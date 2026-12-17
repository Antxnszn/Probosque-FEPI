import { useEffect, useState } from 'react';
import { apiTramite } from './cliente';

const CLASE = {
  cumple: 'estado', no_cumple: 'estado no', registra: 'estado espera', no_aplica: 'estado vacio', prioridad: 'estado espera',
};
type FilaParametro = { parametro: string; medido: string; umbral: string; tono: keyof typeof CLASE; etiqueta: string };
type Lectura = { referencia: number; programa: string; filas: FilaParametro[] };
type Consulta = { id: number; programa: string; medicion: Record<string, string> };
type Resultado = { clave: string; filas?: FilaParametro[]; error?: string };

export function cuerpoParametros(medicion: Consulta['medicion']) {
  const campos = Object.entries(medicion).filter(([campo]) =>
    !['inventario', 'dibujo_poligonos', 'dibujo_activo'].includes(campo));
  return JSON.stringify({ medicion: Object.fromEntries(campos) });
}

export function comprobarParametros(datos: Lectura, id: number, programa: string): FilaParametro[] {
  if (datos?.referencia !== id || datos.programa !== programa || !Array.isArray(datos.filas) ||
      !datos.filas.length || !datos.filas.every((fila) => fila && Object.hasOwn(CLASE, fila.tono) &&
        [fila.parametro, fila.medido, fila.umbral, fila.etiqueta].every((campo) => typeof campo === 'string'))) {
    throw new Error('La evaluación no corresponde a esta solicitud.');
  }
  return datos.filas;
}

function useParametros({ id, programa, medicion }: Consulta) {
  const [resultado, setResultado] = useState<Resultado>();
  const [revision, reintentar] = useState(0);
  const cuerpo = cuerpoParametros(medicion);
  const clave = JSON.stringify([id, programa, cuerpo, revision]);
  useEffect(() => {
    const controlador = new AbortController();
    const { signal } = controlador;
    const espera = window.setTimeout(() => {
      apiTramite<Lectura>(`/solicitudes/${id}/parametros`, { method: 'POST', body: cuerpo, signal })
        .then((datos) => comprobarParametros(datos, id, programa))
        .then((filas) => { if (!signal.aborted) setResultado({ clave, filas }); })
        .catch((causa) => {
          if (!signal.aborted) setResultado({ clave, error: causa instanceof Error ? causa.message : 'No se pudo evaluar la medición' });
        });
    }, 250);
    return () => {
      window.clearTimeout(espera);
      controlador.abort();
    };
  }, [clave, cuerpo, id, programa]);
  return {
    resultado: resultado?.clave === clave ? resultado : undefined,
    reintentar: () => reintentar((anterior) => anterior + 1),
  };
}

const NOTAS: Record<string, string> = {
  CC: 'Los umbrales salen de la convocatoria de Capturando Carbono. La delegación no escribe el 60 %, el 50 %, el 30 %, el 20 % ni los 4 años. Si un parámetro no cumple, esa parte queda fuera de la superficie factible.',
  PSA: 'ANP, índice INECC, APCRMA, acuífero, certificado, vulnerabilidad, apoyos del año anterior y otro pago por servicios ambientales se califican en gabinete. No se capturan en esta visita. El volumen infiltrado es una estimación y no es un umbral.',
  RHF: 'La modalidad uno solo valida el proyecto técnico cuando se solicita. Las reglas no publican una lista de obras de suelo. La planta del diagnóstico es un rango de la tabla: en zona cálida no hay mínimo ni máximo publicados.',
  PS: 'Cada año de mantenimiento tiene su sobrevivencia. La especie navideña preferente no está prohibida.',
  MFS: 'Los rangos de puntaje, la primera cosecha, la zona de alto potencial, la comunidad indígena y la sanción de PROFEPA se califican en gabinete con el expediente. No forman un recorrido de campo.',
};

export function TablaParametros(consulta: Consulta) {
  const { programa } = consulta;
  const { resultado, reintentar } = useParametros(consulta);
  if (!resultado) return <p className="nota" role="status">Consultando parámetros de la convocatoria…</p>;
  if (!resultado.filas) return (
    <p className="aviso" role="alert">
      {resultado.error} <button type="button" className="btn btn-outline" onClick={reintentar}>Reintentar</button>
    </p>
  );
  const { filas } = resultado;
  return (
    <div className="parametros-visita">
      <div className="part-heading"><strong>Parámetros de la convocatoria</strong></div>
      {filas.some((item) => item.tono === 'no_cumple') ? <p><span className="estado no">Fuera de los parámetros</span></p> : filas.some((item) => item.tono === 'cumple' || item.tono === 'prioridad') ? <p><span className="estado">Dentro de los parámetros registrados</span></p> : null}
      <table className="parametros">
        <thead><tr><th>Parámetro</th><th>Medido</th><th>Umbral</th><th>Resultado</th></tr></thead>
        <tbody>
          {filas.map((item) => (
            <tr key={item.parametro}>
              <td>{item.parametro}</td>
              <td>{item.medido}</td>
              <td>{item.umbral}</td>
              <td><span className={CLASE[item.tono]}>{item.etiqueta}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
      {NOTAS[programa] ? <p className="nota">{NOTAS[programa]}</p> : null}
    </div>
  );
}
