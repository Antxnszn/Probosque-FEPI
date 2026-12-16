export type FilaEspecie = { especie: string; arboles_ha?: string; diametro?: string; altura?: string; plantas?: string };

export const ESPECIES_ARBOL = [
  'Pino ocote',
  'Pino triste',
  'Pino blanco',
  'Pino de altura',
  'Oyamel',
  'Encino',
  'Cedro blanco',
  'Mezquite',
  'Huizache',
  'Copal',
  'Tepehuaje',
].map((nombre) => ({ valor: nombre, nombre }));

export function esEntero(valor: string) {
  return valor === '' || /^\d+$/.test(valor);
}
export type MedicionGuardada = {
  sitios?: string;
  inventario?: FilaEspecie[];
  lluvia?: string;
  infiltracion?: string;
  pendiente?: string;
  plantas_vistas?: string;
  obras_suelo?: string;
  cuenca_alta?: string;
};

export function filasEspecie(valor: unknown, modo: 'carbono' | 'plantas'): FilaEspecie[] {
  const lista = Array.isArray(valor) ? valor : [];
  const filas = lista.flatMap((item) => {
    if (!item || typeof item !== 'object') return [];
    const fila = item as FilaEspecie;
    return [{
      especie: String(fila.especie || ''),
      arboles_ha: fila.arboles_ha != null ? String(fila.arboles_ha) : '',
      diametro: fila.diametro != null ? String(fila.diametro) : '',
      altura: fila.altura != null ? String(fila.altura) : '',
      plantas: fila.plantas != null ? String(fila.plantas) : '',
    }];
  });
  return filas.length ? filas : [modo === 'carbono' ? { especie: '', arboles_ha: '', diametro: '', altura: '' } : { especie: '', plantas: '' }];
}

export function filasDesdeTexto(texto: string | undefined, modo: 'carbono' | 'plantas'): FilaEspecie[] {
  if (!texto) return filasEspecie([], modo);
  try {
    return filasEspecie(JSON.parse(texto), modo);
  } catch {
    return filasEspecie([], modo);
  }
}

export function inventarioLimpio(filas: FilaEspecie[], modo: 'carbono' | 'plantas'): FilaEspecie[] {
  return filas.flatMap<FilaEspecie>((fila) => {
    const especie = fila.especie.trim();
    if (!especie) return [];
    if (modo === 'carbono') return [{ especie, arboles_ha: fila.arboles_ha || '0', diametro: fila.diametro || '0', altura: fila.altura || '0' }];
    return [{ especie, plantas: fila.plantas || '0' }];
  });
}

export function textoDesdePlano(programa: string, medicion: Record<string, string>): string {
  const modo = programa === 'PS' ? 'plantas' : 'carbono';
  return textoMedicion(programa, { ...medicion, inventario: inventarioLimpio(filasDesdeTexto(medicion.inventario, modo), modo) });
}

export function textoMedicion(programa: string, medicion?: MedicionGuardada | null): string {
  if (!medicion) return '';
  if (programa === 'CC' && medicion.inventario?.length) {
    const filas = medicion.inventario.filter((fila) => fila.especie).map((fila) => `${fila.especie} ${fila.arboles_ha} árboles/ha, ${fila.diametro} cm, ${fila.altura} m`);
    const sitios = medicion.sitios ? `${medicion.sitios} sitios` : '';
    return [...filas, sitios].filter(Boolean).join(' · ');
  }
  if (programa === 'PSA' && (medicion.lluvia || medicion.infiltracion || medicion.pendiente)) {
    return [`Lluvia ${medicion.lluvia || '—'} mm`, `Infiltración ${medicion.infiltracion || '—'} mm/h`, `Pendiente ${medicion.pendiente || '—'} %`].join(' · ');
  }
  if (programa === 'RHF' && (medicion.plantas_vistas != null && medicion.plantas_vistas !== '' || medicion.obras_suelo != null && medicion.obras_suelo !== '')) {
    return `${medicion.plantas_vistas || '0'} plantas vistas · ${medicion.obras_suelo || '0'} obras de suelo vistas`;
  }
  if (programa === 'PS' && medicion.inventario?.length) {
    return medicion.inventario.filter((fila) => fila.especie).map((fila) => `${fila.especie} ${fila.plantas} plantas`).join(' · ');
  }
  return '';
}

export function TablaEspecies({ modo, filas, disabled, onChange }: { modo: 'carbono' | 'plantas'; filas: FilaEspecie[]; disabled?: boolean; onChange: (filas: FilaEspecie[]) => void }) {
  function poner(indice: number, clave: keyof FilaEspecie, valor: string) {
    onChange(filas.map((fila, actual) => actual === indice ? { ...fila, [clave]: valor } : fila));
  }
  const vacia = modo === 'carbono' ? { especie: '', arboles_ha: '', diametro: '', altura: '' } : { especie: '', plantas: '' };
  return (
    <div className="inventario-especies">
      <table>
        <thead>
          <tr>
            <th>Especie</th>
            {modo === 'carbono' ? <><th>Árboles por hectárea</th><th>Diámetro medio (cm)</th><th>Altura media (m)</th></> : <th>Plantas vistas</th>}
          </tr>
        </thead>
        <tbody>
          {filas.map((fila, indice) => (
            <tr key={indice}>
              <td>{modo === 'carbono' ? <select value={fila.especie} disabled={disabled} onChange={(evento) => poner(indice, 'especie', evento.target.value)}>
                <option value="">Especie</option>
                {ESPECIES_ARBOL.map((especie) => <option key={especie.valor} value={especie.valor}>{especie.nombre}</option>)}
                {fila.especie && !ESPECIES_ARBOL.some((especie) => especie.valor === fila.especie) ? <option value={fila.especie}>{fila.especie}</option> : null}
              </select> : <input value={fila.especie} disabled={disabled} onChange={(evento) => poner(indice, 'especie', evento.target.value)} />}</td>
              {modo === 'carbono' ? <>
                <td><input type="number" min="0" step="any" value={fila.arboles_ha || ''} disabled={disabled} onChange={(evento) => poner(indice, 'arboles_ha', evento.target.value)} /></td>
                <td><input type="number" min="0" step="any" value={fila.diametro || ''} disabled={disabled} onChange={(evento) => poner(indice, 'diametro', evento.target.value)} /></td>
                <td><input type="number" min="0" step="any" value={fila.altura || ''} disabled={disabled} onChange={(evento) => poner(indice, 'altura', evento.target.value)} /></td>
              </> : <td><input type="number" min="0" step="1" value={fila.plantas || ''} disabled={disabled} onChange={(evento) => poner(indice, 'plantas', evento.target.value)} /></td>}
            </tr>
          ))}
        </tbody>
      </table>
      {disabled ? null : <button type="button" className="btn btn-outline" onClick={() => onChange([...filas, vacia])}>Otra especie</button>}
    </div>
  );
}
