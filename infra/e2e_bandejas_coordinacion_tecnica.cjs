const { chromium } = require('playwright');
const assert = require('node:assert/strict');

if (process.env.FEPI_DEMO_AISLADA !== 'probosque-demo-aislado') throw Error('Solo instancia aislada');

(async () => {
  const browser = await chromium.launch({ headless: true });
  for (const correo of ['coordinacion_delegaciones@example.test', 'area_tecnica@example.test']) {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto('http://127.0.0.1:5173/tramite');
    await page.getByRole('button', { name: /Soy personal/ }).click();
    await page.locator('input[name="correo"]').fill(correo);
    await page.locator('input[name="password"]').fill('DemoLocal2026!');
    await page.getByRole('button', { name: 'Entrar', exact: true }).click();
    await page.waitForFunction(() => !!localStorage.getItem('fepi_tramite_cuenta'));
    if (correo.startsWith('area_tecnica')) await page.goto('http://127.0.0.1:5173/tramite/bandeja');
    await page.getByRole('search', { name: 'Filtros de solicitudes' }).waitFor();
    const filtro = page.getByRole('search', { name: 'Filtros de solicitudes' });
    await page.waitForFunction(() => document.querySelectorAll('tbody tr').length > 0);
    const total = await filtro.locator('[aria-live]').innerText();
    const selector = filtro.getByRole('combobox', { name: 'Programa', exact: true });
    console.log(correo, 'resultados iniciales:', total, 'opciones:', await selector.locator('option').count());
    for (const desplegable of await filtro.locator('select').all()) {
      const opciones = await desplegable.locator('option').count();
      if (opciones < 2) continue;
      const primero = await desplegable.locator('option').nth(1).getAttribute('value');
      await desplegable.selectOption(primero);
      assert.notEqual(await filtro.locator('[aria-live]').innerText(), '0 resultados');
      await desplegable.selectOption('');
    }
    const primeraFila = page.locator('tbody tr').first();
    for (const indice of [0, 1, correo.startsWith('area_tecnica') ? 8 : 6]) {
      const texto = (await primeraFila.locator('td').nth(indice).innerText()).trim();
      if (!texto || texto === '—' || texto.startsWith('Sin ')) continue;
      await filtro.getByLabel('Búsqueda').fill(texto);
      assert.notEqual(await filtro.locator('[aria-live]').innerText(), '0 resultados');
      await filtro.getByLabel('Búsqueda').fill('');
    }
    const valor = await selector.locator('option').nth(1).getAttribute('value');
    assert.ok(valor);
    await selector.selectOption(valor);
    assert.ok((await filtro.locator('[aria-live]').innerText()).includes('resultado'));
    await filtro.getByLabel('Búsqueda').fill('no-existe-este-expediente-987654321');
    await page.getByText('No hay solicitudes que coincidan con los filtros.').waitFor();
    assert.equal(await filtro.locator('[aria-live]').innerText(), '0 resultados');
    await filtro.getByRole('button', { name: 'Limpiar filtros' }).click();
    assert.equal(await selector.inputValue(), '');
    assert.equal(await filtro.getByLabel('Búsqueda').inputValue(), '');
    assert.equal(await filtro.locator('[aria-live]').innerText(), total);
    if (correo.startsWith('area_tecnica')) {
      assert.equal(await page.locator('th').filter({ hasText: /^Dictamen técnico$/ }).count(), 1);
      assert.equal(await page.locator('th').filter({ hasText: /^Resultado técnico$/ }).count(), 1);
    }
    console.log('PASS', correo, 'filtros combinados, vacío y limpieza');
    await context.close();
  }
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
