// Ejercicio sobre las cuentas ficticias de recorrido_aislado.py y el frontend de demo.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');

if (process.env.FEPI_DEMO_AISLADA !== 'probosque-demo-aislado') throw new Error('Se requiere el Compose de demostración.');
const base = 'http://127.0.0.1:5173';
const api = base + '/api/tramite/v1';
const programas = ['CC', 'PSA', 'RHF', 'PS', 'MFS'];
const publicar = process.argv.includes('--publicar');

async function entrar(browser, puesto) {
  const page = await browser.newPage();
  page.setDefaultTimeout(10000);
  await page.goto(base + '/tramite');
  await page.getByRole('button', { name: /Soy personal/ }).click();
  await page.locator('input[name="correo"]').fill(puesto + '@example.test');
  await page.locator('input[name="password"]').fill('DemoLocal2026!');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await page.waitForFunction(() => Boolean(localStorage.getItem('fepi_tramite_cuenta')));
  const cuenta = await page.evaluate(() => JSON.parse(localStorage.getItem('fepi_tramite_cuenta')));
  assert.equal(cuenta.puesto, puesto);
  return page;
}

async function leer(page, ruta) {
  const token = await page.evaluate(() => localStorage.getItem('fepi_tramite_token'));
  const r = await page.request.get(api + ruta, { headers: { Authorization: 'Bearer ' + token } });
  assert.equal(r.status(), 200, ruta);
  return r.json();
}

async function validarProyecto(page) {
  const lista = await leer(page, '/listas/propuesta');
  const convocatorias = await leer(page, '/convocatorias');
  assert.equal(convocatorias.length, programas.length);
  for (const p of programas) {
    assert.equal(lista[p].ordenadas.length, 1);
    assert.equal(lista[p].no_factibles.length, 0);
    const item = lista[p].ordenadas[0];
    assert.equal(item.fila.nombre_predio, 'DEMO-PREDIO-REF-' + p);
    assert.equal(item.corte, 'beneficiario');
    const convocatoria = convocatorias.find(c => c.programas[0].clave === p);
    assert.match(convocatoria.titulo, /^DEMO \d\d /);
  }
  return lista;
}

async function editar(page, valor, esperado) {
  const guardada = page.waitForResponse(r => r.url().endsWith('/superficie') && r.request().method() === 'PUT');
  const consulta = page.waitForResponse(r => r.url().endsWith('/listas/propuesta'));
  const input = page.getByRole('textbox', { name: /Ajuste de/ });
  await input.fill('1');
  await input.fill(valor);
  assert.equal((await guardada).status(), 200);
  const respuesta = await consulta;
  assert.equal((await respuesta.json()).CC.ordenadas[0].monto, esperado);
  await page.getByText('Actualizando la propuesta...').waitFor({ state: 'hidden' });
  assert.equal(Number((await input.inputValue()).replace(',', '.')), Number(valor.replace(',', '.')));
}

async function tecnica(browser) {
  const page = await entrar(browser, 'area_tecnica');
  const datos = await validarProyecto(page);
  await page.goto(base + '/tramite/listas');
  for (const [i, p] of programas.entries()) {
    await page.getByRole('tab').nth(i).click();
    await page.getByText(datos[p].ordenadas[0].factores, { exact: true }).waitFor();
    assert.match(await page.getByRole('tab').nth(i).innerText(), /1 con recurso/);
    assert.equal(await page.getByRole('meter').getAttribute('aria-valuenow'), String(datos[p].queda));
  }
  if (!datos.CC.publicada && publicar) {
    await page.getByRole('tab').first().click();
    await editar(page, '2,5', 5000);
    await editar(page, '3', 6000);
    console.log('Dos ajustes rápidos guardados y leídos con sus importes de CC');
  }
  await page.close();
  console.log('Área Técnica verificó orden, factores y saldos de los cinco programas');
}

async function sesion(page, codigo, comite, fecha) {
  await page.getByRole('tab').nth(programas.indexOf(codigo)).click();
  await page.getByText('Voto de la sesión de ' + comite.organo, { exact: true }).waitFor();
  if (comite.reglamento) {
    await page.getByRole('checkbox', { name: /quórum del reglamento/ }).check();
  } else {
    for (const asiento of [...comite.votos, ...comite.voz]) {
      const selector = 'input[name="presencia-' + codigo + '-' + asiento.id + '"]';
      await page.locator(selector).first().check();
    }
    for (const asiento of comite.votos) {
      await page.locator('input[name="voto-' + codigo + '-' + asiento.id + '"]').first().check();
    }
  }
  await page.getByLabel('Número de sesión').fill('PRUEBA-' + codigo);
  await page.getByLabel('Número de acuerdo').fill('A-REF-' + codigo);
  await page.getByLabel('Fecha del acta').fill(fecha);
  const ventana = page.waitForEvent('popup');
  // Chromium sin interfaz no siempre carga el visor de PDF. Observar el Blob
  // entregado al visor sin sustituir la llamada de red ni su contenido.
  await page.evaluate(() => { window.ultimoDocumento = null; });
  const acuse = page.waitForResponse(r => r.url().endsWith('/comite/acuse'));
  await page.getByRole('button', { name: /Firmar acta de/ }).click();
  const respuesta = await acuse;
  assert.equal(respuesta.status(), 200);
  assert.match(respuesta.headers()['content-type'], /application\/pdf/);
  const pdf = await ventana;
  await page.waitForFunction(() => Boolean(window.ultimoDocumento));
  const firma = await page.evaluate(() => window.ultimoDocumento.slice(0, 4).text());
  assert.equal(firma, '%PDF');
  await pdf.close();
  await page.getByRole('link', { name: /Ver la publicación/ }).waitFor();
  console.log('Acuse del Comité y PDF comprobados', codigo);
}

async function comite(browser) {
  const page = await entrar(browser, 'comite');
  const datos = await validarProyecto(page);
  const fecha = (await leer(page, '/fecha-operacion')).valor;
  await page.addInitScript(() => {
    const crear = URL.createObjectURL.bind(URL);
    URL.createObjectURL = (contenido) => {
      if (contenido instanceof Blob && contenido.type === 'application/pdf') window.ultimoDocumento = contenido;
      return crear(contenido);
    };
  });
  await page.goto(base + '/tramite/comite/sesion');
  for (const [i, p] of programas.entries()) {
    await page.getByRole('tab').nth(i).click();
    await page.getByText(datos[p].ordenadas[0].factores, { exact: true }).waitFor();
    assert.equal(await page.locator('article.asiento').count(), datos[p].comite.votos.length + datos[p].comite.voz.length);
    if (publicar && !datos[p].publicada) await sesion(page, p, datos[p].comite, fecha);
  }
  console.log('Comité verificó las mismas propuestas y la composición de todas las sesiones');
  if (!publicar) return;
  await page.goto(base + '/tramite/comite/resultados');
  for (const [i, p] of programas.entries()) {
    if (datos[p].publicada) continue;
    await page.getByRole('tab').nth(i).click();
    await page.getByRole('cell', { name: datos[p].ordenadas[0].fila.folio, exact: true }).waitFor();
    const enviar = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/listas'));
    await page.getByRole('button', { name: 'Publicar en la convocatoria', exact: true }).click();
    const respuesta = await enviar;
    assert.ok(respuesta.ok(), p + ' HTTP ' + respuesta.status() + ' ' + (await respuesta.text()).slice(0, 125));
    const fila = await respuesta.json();
    const acta = fila.listas.find(l => l.programa === p).vigente;
    assert.equal(acta.acuerdo, 'A-REF-' + p);
    assert.equal(acta.beneficiarios.length, 1);
    await page.getByText(/Las listas quedaron en/).waitFor();
    const leida = (await leer(page, '/listas/propuesta'))[p];
    assert.ok(leida.publicada);
    assert.equal(leida.bolsa, datos[p].queda);
    console.log('Publicación y saldo posterior comprobados', p);
  }
}

async function contratos(browser) {
  const page = await entrar(browser, 'administracion_finanzas');
  const filas = await leer(page, '/finanzas/solicitudes');
  const pendientes = filas.filter(f => !f.contrato?.formalizado);
  if (!pendientes.length) {
    console.log('Sin contratos pendientes en esta ejecución');
    return;
  }
  assert.equal(pendientes.length, 5);
  for (const fila of pendientes) {
    await page.goto(base + '/tramite/finanzas');
    await page.getByRole('row').filter({ hasText: fila.folio }).getByRole('link', { name: 'Abrir' }).click();
    await page.getByRole('button', { name: 'Guardar contrato' }).waitFor();
    assert.equal(new URL(page.url()).pathname, '/tramite/finanzas/' + fila.id);
    assert.equal(await page.locator('input[name=clabe]').count(), fila.pide_clabe ? 1 : 0);
    assert.equal(await page.locator('input[name=archivo]').count(), 1);
    console.log('Formulario de contrato accesible desde Finanzas', fila.programa);
  }
  await page.close();
}

(async () => {
  const browser = await chromium.launch();
  try {
    await tecnica(browser);
    await comite(browser);
    await contratos(browser);
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
