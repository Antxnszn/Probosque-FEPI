const { chromium } = require('playwright');
const assert = require('node:assert/strict');
if (process.env.FEPI_DEMO_AISLADA !== 'probosque-demo-aislado') throw Error('Solo se admite la instancia aislada');
(async () => {
 const browser = await chromium.launch({ headless: true });
 async function entrar(correo, personal) {
  const context = await browser.newContext({ acceptDownloads: true }); const page = await context.newPage();
  await page.goto('http://127.0.0.1:5173/tramite');
  await page.getByRole('button', { name: personal ? /Soy personal/ : /Soy solicitante/ }).click();
  if (!personal) await page.getByRole('button', { name: 'Ya tengo cuenta' }).click();
  await page.locator('input[name="correo"]').fill(correo); await page.locator('input[name="password"]').fill('DemoLocal2026!');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click(); await page.waitForFunction(() => !!localStorage.getItem('fepi_tramite_cuenta'));
  return { context, page };
 }
 for (const [correo, personal, editable] of [['area_tecnica@example.test',true,true],['solicitante01@example.test',false,false],['coordinacion_delegaciones@example.test',true,false]]) {
  const {context,page} = await entrar(correo,personal); await page.goto('http://127.0.0.1:5173/tramite/solicitudes/87/visita');
  await page.getByRole('heading',{name:'Visita técnica'}).waitFor(); await page.getByRole('heading',{name:'Comprobante de visita'}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Guardar programación'}).count(),editable ? 1 : 0);
  assert.ok((await page.locator('body').innerText()).includes('2026-12-20') || await page.locator('input[type=date]').inputValue() === '2026-12-20');
  const descarga = page.waitForEvent('download'); await page.getByRole('button',{name:'Descargar PDF'}).click(); assert.equal((await descarga).suggestedFilename(),'comprobante-visita.pdf');
  console.log('PASS',correo,'consulta y descarga'); await context.close();
 }
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
