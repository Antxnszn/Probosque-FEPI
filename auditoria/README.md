# Framework de auditoría funcional del trámite

Plantilla inicial para CC, PSA y RHF. Contiene únicamente un smoke test de la puerta pública `/tramite`; no comprueba reglas de negocio, disponibilidad del backend ni la funcionalidad de los programas.

## Infraestructura existente

El repositorio ya tiene pruebas Pytest en `services/*/tests`, pruebas de componentes en `frontend/src` y scripts E2E de Playwright en `infra/e2e_*.cjs`. Esta plantilla no los sustituye. Para controlar la instalación solicitada de Firefox Developer Edition utiliza Selenium/WebDriver BiDi: Playwright depende de una compilación especial de Firefox y no garantiza compatibilidad con esa instalación.

## Instalación y ejecución

Desde `auditoria/`, instalar con `uv sync --directory .`. Selenium Manager necesita acceso a la red para obtener geckodriver si no está instalado; también puede usarse un geckodriver compatible disponible en `PATH`. Firefox Developer Edition debe estar instalado. No se instala ni levanta el frontend automáticamente.

```sh
AUDIT_FRONTEND_URL=http://127.0.0.1:5173 AUDIT_HEADLESS=1 uv run --directory . pytest -q
AUDIT_FRONTEND_URL=http://127.0.0.1:5173 AUDIT_HEADLESS=0 uv run --directory . pytest -q
```

Variables: `AUDIT_FRONTEND_URL` (origen del frontend), `AUDIT_BACKEND_URL` (origen del backend, por defecto `http://127.0.0.1:8000`), `AUDIT_FIREFOX_BINARY` (ruta del ejecutable, por defecto macOS `/Applications/Firefox Developer Edition.app/Contents/MacOS/firefox`), `AUDIT_HEADLESS` (`1` o `0`), `AUDIT_OUTPUT` (directorio de resultados) y `AUDIT_DATABASE_URL` (DSN opcional, no incluir credenciales en archivos versionados). `AUDIT_BACKEND_URL` está disponible para futuros clientes; el smoke no lo utiliza. La prueba requiere frontend accesible con la ruta `/tramite` y el encabezado público esperado.

## Componentes y límites

Cada prueba usa un perfil y sesión de navegador nuevos. BiDi registra metadatos de peticiones y respuestas, fallos de red y mensajes de consola de nivel error; no guarda cabeceras ni cuerpos y elimina query y fragmento de las URL. Una captura de pantalla y los eventos se guardan en `resultados/` por prueba; los resultados y tiempos de Pytest se guardan en JSON y CSV por ejecución. Los mensajes de consola, rutas y capturas podrían contener datos sensibles: resguardar estos archivos y no publicarlos sin revisión. Si Firefox o BiDi no arranca, la prueba falla y no hay captura de pantalla.

`framework/database.py` inicia una transacción de solo lectura y revierte al cerrar. Usar además una cuenta PostgreSQL sin privilegios de escritura; no es una barrera para otras conexiones o para el backend. `framework/api.py` proporciona un cliente HTTPX base: sus métodos de escritura no están bloqueados técnicamente.

Las pruebas futuras que modifiquen información deben marcarse `mutates`; actualmente esa marca bloquea la ejecución. La marca no detecta automáticamente escritura no declarada. Antes de habilitarlas se necesita un entorno aislado completo (frontend, servicios, bases de datos y almacenamiento), datos de prueba, verificación de destinos y limpieza segura. Una transacción local no revierte cambios hechos por el backend. No apuntar dichas pruebas a datos existentes.
