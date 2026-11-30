import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, '..');

async function main() {
  const vite = await createServer({
    root,
    logLevel: 'error',
    server: { middlewareMode: true },
    appType: 'custom',
  });

  try {
    const mod = await vite.ssrLoadModule('/src/features/forest-viewer/__tests__/ForestViewer.test.tsx');
    const summary = await mod.runForestViewerTests();
    console.log(`\nForest Viewer Test Suite: ${summary.passed}/${summary.total} tests passed.`);
    if (summary.failed > 0) {
      process.exitCode = 1;
    }
  } finally {
    await vite.close();
  }
}

main().catch((err) => {
  console.error('Fatal test runner error:', err);
  process.exit(1);
});
