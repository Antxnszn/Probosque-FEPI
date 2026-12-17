import os from 'node:os';
import path from 'node:path';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

const vite = await createServer({
  root,
  cacheDir: path.join(os.tmpdir(), 'fepi-informe-visita', 'cache'),
  logLevel: 'error',
  server: { middlewareMode: true },
  appType: 'custom',
});

try {
  const { prepararDatos, formatearValor, CAMPOS } = await vite.ssrLoadModule('/src/features/tramite/InformeVisita.tsx');
  const datos = { tala: 'no', plagas: 'no', incendio: 'no', cambio_suelo: 'no', clase_agua: 'permanente', cuenca_alta: '60', cuenca_media: '40', tramos: [{ concepto: 'templado', cobertura: '80' }, { concepto: 'tropical', cobertura: '65' }] };
  const preparado = prepararDatos(datos);
  assert.deepEqual(preparado, datos);
  preparado.tramos[0].cobertura = '81';
  assert.equal(datos.tramos[0].cobertura, '80');
  assert.match(formatearValor(datos.tramos), /Bosque templado.*80.*Bosque tropical.*65/);
  for (const clave of ['cuenca_alta', 'cuenca_media', 'tala', 'plagas', 'incendio', 'cambio_suelo', 'clase_agua']) assert.ok(CAMPOS.PSA.some((campo) => campo.clave === clave));
  for (const tramos of [[{ concepto: 'maderable', zona: 'templada', densidad: '80' }], [{ concepto: 'preservacion_2024', zona: 'templada', sobrevivencia: '60' }], [{ concepto: 'mantenimiento_2024', sobrevivencia: '70' }]]) assert.deepEqual(prepararDatos({ tramos }).tramos, tramos);
  assert.deepEqual(prepararDatos({ poligonos: '1, 2' }).poligonos, ['1', '2']);
  const { comprobarParametros, cuerpoParametros } = await vite.ssrLoadModule('/src/features/tramite/TablaParametros.tsx');
  const campos = { rhf_2024_zona: 'calida', poligono_2: '0.25' };
  assert.deepEqual(JSON.parse(cuerpoParametros({ ...campos, inventario: '[]', dibujo_activo: '[]', dibujo_poligonos: '[]' })),
    { medicion: campos });
  const fila = { parametro: 'Superficie', medido: '2 ha', umbral: 'Mínimo 0.5 ha', tono: 'cumple', etiqueta: 'Cumple' };
  for (const programa of ['CC', 'PSA', 'RHF', 'PS', 'MFS']) {
    const lectura = { referencia: 5, programa, filas: [fila] };
    assert.deepEqual(comprobarParametros(lectura, 5, programa), [fila]);
    for (const cambio of [{ referencia: 9 }, { programa: 'otro' }, { filas: [] }, { filas: [{ ...fila, tono: 'otro' }] }]) {
      assert.throws(() => comprobarParametros({ ...lectura, ...cambio }, 5, programa), /no corresponde/);
    }
  }
  console.log('Informe: estructura y campos de medición verificados.');
} finally {
  await vite.close();
}
