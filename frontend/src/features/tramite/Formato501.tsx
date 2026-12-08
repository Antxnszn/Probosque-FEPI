import { useState } from 'react';
import { abrirArchivo, apiTramite, descargarArchivo } from './cliente';

type ArchivoPreliminar = { id: number; nombre: string };

export function Formato501({ solicitudId, archivoInicial }: { solicitudId: number; archivoInicial?: ArchivoPreliminar | null }) {
  const [archivo, setArchivo] = useState(archivoInicial || null);
  const [error, setError] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const ruta = archivo ? `/api/tramite/v1/solicitudes/${solicitudId}/archivos/${archivo.id}` : '';

  async function generar() {
    setError('');
    setOcupado(true);
    try {
      setArchivo(await apiTramite<ArchivoPreliminar>(`/solicitudes/${solicitudId}/fo-pb-501-preliminar`, { method: 'POST' }));
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : 'No se pudo generar el documento');
    } finally {
      setOcupado(false);
    }
  }

  return <section className="bloque">
    <h2>FO-PB-501 preliminar</h2>
    <p className="nota">Resumen preliminar de los datos guardados. No es válido para trámites oficiales.</p>
    <div className="acciones">
      <button type="button" className="btn btn-outline" disabled={ocupado} onClick={generar}>{archivo ? 'Actualizar preliminar' : 'Generar preliminar'}</button>
      {archivo ? <button type="button" className="btn btn-outline" onClick={() => abrirArchivo(ruta).catch(() => setError('No se pudo abrir el documento'))}>Ver PDF</button> : null}
      {archivo ? <button type="button" className="btn btn-outline" onClick={() => descargarArchivo(ruta, archivo.nombre).catch(() => setError('No se pudo descargar el documento'))}>Descargar PDF</button> : null}
    </div>
    {error ? <p className="aviso">{error}</p> : null}
  </section>;
}
