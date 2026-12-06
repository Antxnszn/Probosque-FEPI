import assert from 'node:assert/strict';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { createServer } from 'vite';

const cuenta = { id: 1, clase: 'personal', puesto: 'convocatorias', nombre: 'Responsable', correo: 'a@b.test' };
const token = `${Buffer.from(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 3600 })).toString('base64url')}.firma`;
const valores = new Map([['fepi_tramite_token', token], ['fepi_tramite_cuenta', JSON.stringify(cuenta)]]);
globalThis.localStorage = { getItem: (clave) => valores.get(clave) ?? null };

const vite = await createServer({ logLevel: 'error', server: { middlewareMode: true }, appType: 'custom' });
try {
  const { FormularioConvocatoria } = await vite.ssrLoadModule('/src/features/tramite/Convocatorias.tsx');
  const html = renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: ['/tramite/convocatorias/nueva'] },
    createElement(Routes, null, createElement(Route, { path: '/tramite/convocatorias/nueva', element: createElement(FormularioConvocatoria) }))));
  assert.match(html, /Nombres de documentos requeridos, uno por línea/);
  assert.match(html, /Agregar anexo/);
  assert.equal((html.match(/type="checkbox" name="programa"/g) || []).length, 5);
  console.log('Convocatorias: formulario de programas, documentos y anexos verificado.');
} finally {
  await vite.close();
}
