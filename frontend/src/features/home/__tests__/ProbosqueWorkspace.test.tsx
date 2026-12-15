import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { ProbosqueWorkspace } from '../ProbosqueWorkspace';

function assertTrue(condition: boolean, message: string): void {
  if (!condition) {
    throw new Error(`Assertion failed: ${message}`);
  }
}

export function runHomeTests(): { passed: number; failed: number; total: number } {
  const html = renderToStaticMarkup(
    <MemoryRouter initialEntries={['/']}>
      <ProbosqueWorkspace />
    </MemoryRouter>,
  );

  const checks: Array<{ name: string; fn: () => void }> = [
    {
      name: 'Renders universal onboarding heading and public links',
      fn: () => {
        assertTrue(html.includes('¿Qué deseas consultar o tramitar hoy?'), 'Missing welcoming heading');
        assertTrue(html.includes('href="/visor"'), 'Missing /visor link');
        assertTrue(html.includes('href="/visor/histogramas"'), 'Missing /visor/histogramas link');
        assertTrue(html.includes('href="/visor/incendios"'), 'Missing /visor/incendios link');
        assertTrue(html.includes('href="/tramite"'), 'Missing /tramite link');
        assertTrue(html.includes('href="/tramite/convocatorias"'), 'Missing /tramite/convocatorias link');
      },
    },
    {
      name: 'Does not expose internal, admin, technician, or sensitive routes',
      fn: () => {
        assertTrue(!html.includes('/admin'), 'Must not link to /admin');
        assertTrue(!html.includes('/app'), 'Must not link to /app');
        assertTrue(!html.includes('/login'), 'Must not link to /login');
        assertTrue(!html.includes('/gestion'), 'Must not link to /gestion');
      },
    },
    {
      name: 'Does not render sensitive dossiers, beneficiary data, or internal tools',
      fn: () => {
        assertTrue(!html.includes('Acceso rápido a expedientes'), 'Must not show quick access to dossiers');
        assertTrue(!html.includes('Ver expediente'), 'Must not show dossier action button');
        assertTrue(!html.includes('Clave catastral'), 'Must not show cadastral key column');
        assertTrue(!html.includes('Panel directivo'), 'Must not show admin panel card');
        assertTrue(!html.includes('Técnico de campo'), 'Must not show field technician card');
        assertTrue(!html.includes('Estado de servicios'), 'Must not show service health card');
      },
    },
  ];

  let passed = 0;
  let failed = 0;

  for (const check of checks) {
    try {
      check.fn();
      console.log(`  [PASS] ${check.name}`);
      passed += 1;
    } catch (err) {
      console.error(`  [FAIL] ${check.name}:`, err);
      failed += 1;
    }
  }

  return { passed, failed, total: checks.length };
}
