/* Pruebas de navegador contra los servicios reales de la instancia aislada. */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');

if (process.env.FEPI_DEMO_AISLADA !== 'probosque-demo-aislado') throw new Error('Solo se admite la instancia aislada.');
const base = 'http://127.0.0.1:5173';
const password = 'DemoLocal2026!';
const puestos = ['convocatorias', 'coordinacion_delegaciones', 'unidad_juridica', 'area_tecnica', 'comite',
  'administracion_finanzas', 'seguimiento', 'gestion_documental', 'uippe', 'fiduciaria', 'organo_control'];
const cuentas = [['arranque@example.test', 'super_admin'], ...puestos.map(p => [`${p}@example.test`, p]),
  ...Array.from({ length: 9 }, (_, i) => [`delegacion${String(i + 1).padStart(2, '0')}@example.test`, 'delegacion'])];
const rutas = { convocatorias: '/tramite/convocatorias', coordinacion_delegaciones: '/tramite/bandeja',
  unidad_juridica: '/tramite/bandeja', area_tecnica: '/tramite/bandeja', comite: '/tramite/comite',
  administracion_finanzas: '/tramite/finanzas', seguimiento: '/tramite/seguimiento', gestion_documental: '/tramite/archivo',
  uippe: '/tramite/indicadores', fiduciaria: '/tramite/fiduciaria', organo_control: '/tramite/quejas', delegacion: '/tramite/bandeja' };
const resultados = [];

async function prueba(nombre, fn) {
  try { await fn(); resultados.push({ nombre, estado: 'aprobada' }); console.log(`APROBADA ${nombre}`); }
  catch (error) { resultados.push({ nombre, estado: 'fallida', detalle: String(error.message).slice(0, 500) }); console.error(`FALLIDA ${nombre}: ${error.message}`); }
}

async function entrar(page, correo, solicitante = false) {
  await page.goto(`${base}/tramite`);
  await page.getByRole('button', { name: solicitante ? /Soy solicitante/ : /Soy personal/ }).click();
  if (solicitante) await page.getByRole('button', { name: 'Ya tengo cuenta' }).click();
  await page.locator('input[name="correo"]').fill(correo);
  await page.locator('input[name="password"]').fill(password);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await page.waitForFunction(() => Boolean(localStorage.getItem('fepi_tramite_cuenta')));
  return page.evaluate(() => JSON.parse(localStorage.getItem('fepi_tramite_cuenta')));
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  for (const [correo, puesto] of cuentas) {
    await prueba(`HU-02/HU-03 acceso ${correo}`, async () => {
      const context = await browser.newContext(); const page = await context.newPage();
      try {
        const cuenta = await entrar(page, correo);
        assert.equal(cuenta.puesto, puesto);
        const permisos = await page.evaluate(async () => {
          const token = localStorage.getItem('fepi_tramite_token');
          const headers = { Authorization: `Bearer ${token}` };
          return { cuentas: (await fetch('/api/tramite/v1/cuentas', { headers })).status,
            indicadores: (await fetch('/api/tramite/v1/indicadores', { headers })).status };
        });
        assert.equal(permisos.cuentas, puesto === 'super_admin' ? 200 : 403);
        assert.equal(permisos.indicadores, puesto === 'uippe' ? 200 : 403);
        if (rutas[puesto]) {
          await page.goto(base + rutas[puesto]);
          await page.locator('main h1').first().waitFor();
        }
        await page.getByRole('button', { name: 'Salir', exact: true }).click();
        await page.waitForFunction(() => !localStorage.getItem('fepi_tramite_cuenta'));
      } finally { await context.close(); }
    });
  }
  await prueba('HU-01/HU-09 solicitante y consulta propia', async () => {
    const context = await browser.newContext(); const page = await context.newPage();
    try {
      const cuenta = await entrar(page, 'solicitante01@example.test', true);
      assert.equal(cuenta.clase, 'solicitante');
      await page.goto(base + '/tramite/expediente');
      await page.getByText(/DEMO-PREDIO-/).first().waitFor();
      const estado = await page.evaluate(async () => {
        const token = localStorage.getItem('fepi_tramite_token');
        const respuesta = await fetch('/api/tramite/v1/cuentas', { headers: { Authorization: `Bearer ${token}` } });
        return respuesta.status;
      });
      assert.equal(estado, 403);
    } finally { await context.close(); }
  });
  for (let i = 2; i <= 15; i++) {
    const correo = `solicitante${String(i).padStart(2, '0')}@example.test`;
    await prueba(`HU-01 acceso ${correo}`, async () => {
      const context = await browser.newContext(); const page = await context.newPage();
      try {
        const cuenta = await entrar(page, correo, true);
        assert.equal(cuenta.clase, 'solicitante');
        await page.getByRole('button', { name: 'Salir', exact: true }).click();
        await page.waitForFunction(() => !localStorage.getItem('fepi_tramite_cuenta'));
      } finally { await context.close(); }
    });
  }
  await prueba('HU-04 consulta pública de convocatorias', async () => {
    const context = await browser.newContext(); const page = await context.newPage();
    try {
      await page.goto(base + '/tramite/convocatorias');
      await page.getByText(/DEMO [0-9]{2}/).first().waitFor();
    } finally { await context.close(); }
  });
  await prueba('HU-13 a HU-18 dictámenes, contrato y entrega en expediente', async () => {
    const context = await browser.newContext(); const page = await context.newPage();
    try {
      await entrar(page, 'solicitante04@example.test', true);
      await page.goto(base + '/tramite/expediente');
      await page.getByRole('heading', { name: /Dictamen jurídico/ }).first().waitFor();
      await page.getByRole('heading', { name: /Dictamen técnico/ }).first().waitFor();
      await page.getByRole('heading', { name: /Resolución del comité/ }).first().waitFor();
      await page.getByRole('heading', { name: /Contrato/ }).first().waitFor();
      await page.getByRole('heading', { name: /Entrega ya realizada/ }).first().waitFor();
    } finally { await context.close(); }
  });
  await prueba('HU-20/HU-21 cierre en expediente', async () => {
    const context = await browser.newContext(); const page = await context.newPage();
    try {
      await entrar(page, 'solicitante05@example.test', true);
      await page.goto(base + '/tramite/expediente');
      await page.getByRole('heading', { name: /Resultado del apoyo/ }).first().waitFor();
      await page.getByText('El apoyo quedó en cierre.').first().waitFor();
    } finally { await context.close(); }
  });
  await browser.close();
  console.log(JSON.stringify({ total: resultados.length, aprobadas: resultados.filter(x => x.estado === 'aprobada').length,
    fallidas: resultados.filter(x => x.estado === 'fallida'), cobertura: 'Acceso HU-01 a HU-04 y HU-09; consulta de evidencias HU-13 a HU-18, HU-20 y HU-21. No cubre la ejecución de todas las transiciones.' }, null, 2));
  if (resultados.some(x => x.estado === 'fallida')) process.exitCode = 1;
})().catch(error => { console.error(error); process.exitCode = 1; });
