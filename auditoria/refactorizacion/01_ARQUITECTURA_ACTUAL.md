# Arquitectura comprobada antes de los cambios

La revisión se hizo en `67201f389a8bb998b452331f858f72a356897d0a`. Se leyeron AGENTS, README, los seis `app/main.py`, las dos variantes de Compose, Nginx, migraciones, modelos, proxies, pruebas y entradas React. El [inventario](03_INVENTARIO_COMPONENTES.md) y las matrices de [operaciones](04_MATRIZ_RESPONSABILIDADES.md) y [rutas](07_TRAZABILIDAD_ENDPOINTS.md) permiten volver al código de origen.

## Recorrido comprobado

1. `frontend/src/App.tsx:38–124` monta el trámite. `features/tramite/cliente.ts:71–154` aporta sesión, JSON, multipart y descarga. `features/gestion/GestionEstructuraPage.tsx:47,76` consume salud y bus. Nginx separa `/api/tramite` y `/api/v1`. El Compose principal además publica puertos individuales de los servicios.
2. El Orquestador (8010) monta `tramite`, `convocatorias_proxy` y `solicitudes_proxy`. Resuelve sesión, cuentas, permisos y nombres, añade lectura de fechas, llama por HTTPX y mantiene un comodín 501/405 al final. La prueba del bus usa Redis Streams. Una conexión de salud o de eco no demuestra integración del trámite.
3. Convocatorias (8011) monta `negocio`. Escribe cuatro tablas de negocio y archivos, incluidos el resultado PDF y el historial de listas. Valida fechas, unicidad del programa, visibilidad y anexos. No se hallaron políticas de cuenca o tarifas en este servicio.
4. Expediente Digital (8012) monta solicitudes, comité, formalización, entregas, pedidos, seguimiento, cierre, presupuesto y reintegro. Mantiene quince modelos y documentos físicos. Atiende 92 métodos de negocio y siete de sistema. Incluye reglas de dictamen, elegibilidad, publicación, contrato, importes, reintegro y métricas. El guardado de listas de Convocatorias es otro paso posterior al commit de Expediente.
5. Dictaminación (8013), Formalización y Seguimiento (8014) y Métricas y Cierre (8015) solo montan salud, eco y un marcador 501 en la línea base. Sus tablas sí existen en bases recién migradas. Cada `negocio.py` asume otro contrato y otro estado de datos. El de Expediente también queda fuera. Ninguno debe activarse completo. Las 33 operaciones se detallan al final de 07.
6. `services/platform-api` es histórico. Sus seis directorios de módulos solo contienen README, sin router ni proceso en Compose. `services/README.md` confirma el reemplazo. No se encontró importación activa ni referencia de cliente a `/api/platform`. Se mantiene como referencia. El límite con PROBOSQUE documentado en `docs/architecture/module-boundaries.md` sigue siendo aplicable, aunque su descripción del proceso administrativo es anterior.

## Aspectos que condicionan el cambio

- La resolución vigente, la FK documental, la solicitud y el incremento presupuestal se modifican en la misma transacción de Expediente. También están vinculados visita, caso de reintegro, acuerdo y depósito. Cambiar el escritor mediante dos commits HTTP independientes perdería atomicidad.
- Hay dos accesos diferentes a contratos. La bandeja de Finanzas y la adhesión de Área Técnica usan archivos y requisitos distintos. Las rutas de entregas históricas del frontend redirigen a pedidos, pero sus métodos siguen montados en la API.
- `ListasVista.tsx` define importes iniciales, preferencias y cálculos de propuesta. El servidor guarda el monto de la lista, con otra estimación cuando falta una marca. El cierre consulta pagos avisados. No se deduce el pago efectivo de un aviso ni una regla legal del código.
- La clave efectiva es `PSA`. PSAHEM es la denominación del programa. No se introducen alias persistentes. Los períodos observados son fechas o parámetros existentes de 2026 y antecedentes 2023–2025. El expediente carece de una clave fiscal uniforme.
- La auditoría previa local `../ANALISIS_ESTRUCTURAL.md` y su CSV son estáticos y cubren un estado previo de líneas. Se cotejaron las declaraciones con OpenAPI y los montajes efectivos. No se regeneraron los originales del usuario.
