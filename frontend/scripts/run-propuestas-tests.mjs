import assert from 'node:assert/strict';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const vite = await createServer({
  root,
  cacheDir: path.join(os.tmpdir(), 'fepi-propuestas', 'cache'),
  logLevel: 'error',
  server: { middlewareMode: true, hmr: false },
  appType: 'custom',
});

try {
  const { comprobarPropuestas, renglonesPublicados } = await vite.ssrLoadModule('/src/features/tramite/propuestas.ts');
  const lista = {
    comite: { quorum: 4 },
    bolsa: 100, queda: 0,
    ordenadas: [
      { fila: { id: 4 }, corte: 'sin_cuota', hectareas: null, monto: null, modalidad: 'N/A', motivo_espera: 'Sin cuota' },
      { fila: { id: 1 }, corte: 'beneficiario', hectareas: 2.25, monto: 100, modalidad: 'Modalidad uno' },
      { fila: { id: 2 }, corte: 'espera', hectareas: 0, monto: 0, modalidad: 'Navidad', motivo_espera: 'Sin pago' },
    ],
    no_factibles: [{ fila: { id: 3 }, motivo: 'Dictamen jurídico no procedente.' }],
  };
  const datos = { CC: lista, PSA: lista, RHF: lista, PS: lista, MFS: lista };
  assert.equal(comprobarPropuestas(datos), datos);
  assert.throws(() => comprobarPropuestas({ ...datos, PS: undefined }), /propuesta completa/);
  assert.throws(() => comprobarPropuestas({ ...datos, MFS: { ...lista, queda: null } }), /propuesta completa/);
  assert.deepEqual(renglonesPublicados(lista), [
    { solicitud_id: 1, corte: 'beneficiario', modalidad: 'Modalidad uno', superficie: '2.25', monto: '100', motivo: '', lugar: null },
    { solicitud_id: 4, corte: 'espera', modalidad: 'N/A', superficie: null, monto: null, motivo: 'Sin cuota', lugar: 1 },
    { solicitud_id: 2, corte: 'espera', modalidad: 'Navidad', superficie: '0', monto: '0', motivo: 'Sin pago', lugar: 3 },
    { solicitud_id: 3, corte: 'no_factible', modalidad: '', superficie: null, monto: null, motivo: 'Dictamen jurídico no procedente.', lugar: null },
  ]);
  console.log('Propuestas verificadas para los cinco programas, sin saldos sustitutos y con lugares de espera.');
} finally {
  await vite.close();
}
