const { chromium } = require('playwright');
const assert = require('node:assert/strict');
if (process.env.FEPI_DEMO_AISLADA !== 'probosque-demo-aislado') throw Error('Solo instancia aislada');

(async () => {
  const browser = await chromium.launch({ headless: true });
  for (const correo of ['area_tecnica@example.test', 'coordinacion_delegaciones@example.test']) {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto('http://127.0.0.1:5173/tramite');
    await page.getByRole('button', { name: /Soy personal/ }).click();
    await page.locator('input[name="correo"]').fill(correo);
    await page.locator('input[name="password"]').fill('DemoLocal2026!');
    await page.getByRole('button', { name: 'Entrar', exact: true }).click();
    await page.waitForFunction(() => !!localStorage.getItem('fepi_tramite_cuenta'));
    await page.goto('http://127.0.0.1:5173/tramite/solicitudes/89/informe-visita');
    await page.getByRole('heading', { name: 'Informe de visita técnica' }).waitFor();
    await page.getByRole('heading', { name: 'Superficie' }).waitFor();
    await page.getByRole('heading', { name: 'Documentación' }).waitFor();
    assert.equal(await page.getByRole('button', { name: 'Guardar borrador' }).count(), 0);
    assert.equal(await page.getByRole('button', { name: 'Finalizar informe' }).count(), 0);
    console.log('PASS consulta sin edición:', correo);
    await context.close();
  }
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto('http://127.0.0.1:5173/tramite');
  await page.getByRole('button', { name: /Soy personal/ }).click();
  await page.locator('input[name="correo"]').fill('delegacion02@example.test');
  await page.locator('input[name="password"]').fill('DemoLocal2026!');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await page.waitForFunction(() => !!localStorage.getItem('fepi_tramite_cuenta'));
  for (const [id, etiqueta] of [[89, 'Densidad de arbolado'], [90, 'Cobertura forestal'], [91, 'Cobertura de copa'], [92, 'Especies forestales'], [93, 'Masa arbolada aprovechable']]) {
    await page.goto(`http://127.0.0.1:5173/tramite/solicitudes/${id}/informe-visita`);
    await page.getByText(etiqueta, { exact: false }).first().waitFor();
    if (id === 93) assert.equal(await page.getByLabel('Fecha efectiva de visita').count(), 0);
  }
  await page.goto('http://127.0.0.1:5173/tramite/solicitudes/89/informe-visita');
  await page.getByLabel('Técnico que realizó la inspección').fill('Técnica ficticia');
  await page.locator('textarea').first().fill('Observación ficticia de prueba');
  await page.getByLabel('Densidad de arbolado (%)').fill('42');
  await page.getByRole('button', { name: 'Guardar borrador' }).click();
  await page.getByText('Informe guardado.').waitFor();
  await page.reload();
  await page.getByLabel('Densidad de arbolado (%)').waitFor();
  assert.equal(await page.getByLabel('Densidad de arbolado (%)').inputValue(), '42');
  assert.equal(await page.locator('textarea').first().inputValue(), 'Observación ficticia de prueba');
  await page.getByLabel('Tipo de documento').selectOption('acta');
  await page.getByLabel('Archivo PDF').setInputFiles({ name: 'acta-prueba.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4\n%%EOF') });
  await page.getByRole('button', { name: 'Adjuntar documento' }).click();
  await page.getByText('Documento guardado.', { exact: false }).waitFor();
  await page.getByRole('checkbox').last().check();
  await page.getByRole('button', { name: 'Guardar borrador' }).click();
  await page.getByText('Informe guardado.').waitFor();
  await page.reload();
  await page.getByRole('checkbox').last().waitFor();
  assert.equal(await page.getByRole('checkbox').last().isChecked(), true);
  console.log('PASS Delegación: programas, borrador, documento y recuperación');
  await context.close();
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
