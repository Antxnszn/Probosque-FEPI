# Plan de Cierre MVP y Auditoría Técnica — Visor Forestal Multitemporal (`/visor`)

| Atributo de Control | Detalle Oficial |
|---|---|
| **Código de Plan** | `PLAN-VISOR-MVP-PRS-v2.1` |
| **Documento Base** | `DOC-01-SCRUM-VISOR` (Versión 2.1 — Usuario Cliente + Mockups MVP) |
| **Catálogo de Historias** | `docs/architecture/visor-satelital-historias-usuario.md` (`HU-VIS-01` a `HU-VIS-24`) |
| **Rama Base de Integración** | `develop` (commit base `7362691`) |
| **Módulo / Frontera** | `PROBOSQUE · Visor Forestal Multitemporal (Monitoreo Satelital 2010–2025)` |
| **Fecha de Emisión** | 19 de noviembre de 2026 |
| **Estado** | Completado (Fases 1, 2 y 3 implementadas y verificadas en PRs #1 a #9) |

---

## 1. Arquitectura, Fronteras del Módulo y Dependencias

Conforme a las reglas del repositorio (`AGENTS.md`) y a `docs/architecture/module-boundaries.md`, el Visor Forestal Multitemporal es propiedad del subsistema PROBOSQUE y se expone públicamente en la ruta `/visor` sin inicio de sesión.

### 1.1 Fronteras de Implementación en el Monorepo

| Capa / Componente | Ruta en Repositorio | Responsabilidad dentro del Plan |
|---|---|---|
| **Frontend del Visor** | `frontend/src/features/forest-viewer/**` | Vista pública `/visor`, componentes Claymorfismo (`1440x900`), MapLibre GL, cortinilla sincronizada, gráficas SVG y cliente HTTP. |
| **Respaldos Estáticos** | `frontend/public/data/**` | Catálogo municipal INEGI y geometrías GeoJSON simplificadas de respaldo. |
| **API y Servicios Backend** | `modules/probosque/backend/app/api/v1/forest.py`<br>`modules/probosque/backend/app/services/forest_service.py`<br>`modules/probosque/backend/app/models/forest.py`<br>`modules/probosque/backend/app/schemas/forest.py` | 9 endpoints `GET /api/v1/forest/*`, motor SQLAlchemy singleton, cliente asíncrono de teselas, modelos relacionales y migraciones Alembic. |
| **Pipelines ETL y Config** | `modules/probosque/pipelines/configs/**`<br>`modules/probosque/pipelines/scripts/**` | Catálogo YAML de 17 clases (`probosque-v1.0`), fuentes científicas, ingesta MapBiomas, transiciones, pérdida arbórea Hansen y auditoría `126x16`. |
| **Contrato de Integración** | `contracts/probosque/openapi.json` | Especificación OpenAPI 3.1 exportada con las rutas y esquemas de `/api/v1/forest/*`. |
| **Infraestructura y Pruebas** | `modules/probosque/backend/tests/test_forest_endpoints.py`<br>`frontend/Dockerfile`<br>`infra/nginx/nginx.conf` | Pruebas unitarias e integración con `uv run`, suite Vitest en frontend y despliegue estático Nginx con rate limiting. |

> **Restricción Arquitectónica:** Queda prohibido acoplar modelos SQLAlchemy o sesiones de `modules/probosque` con `services/orquestador`, `services/convocatorias`, `services/expediente-digital`, `services/dictaminacion`, `services/formalizacion-seguimiento` o `services/metricas-cierre`.

### 1.2 Dependencias Técnicas y Herramientas

- **Backend (Python >= 3.12):** Gestión y ejecución exclusiva con `uv` (`uv run --directory modules/probosque/backend pytest`, `uv add`, `uv sync`). Librerías clave: `fastapi`, `sqlalchemy>=2.0.35`, `alembic>=1.13.3`, `httpx>=0.27.2`, `pydantic>=2.9.0`, `pyyaml`.
- **Frontend (React 19 + TypeScript + Vite 8):** `maplibre-gl^6.14.0`, `lucide-react`, `react-router-dom^7.18.4`, `tailwindcss^4.3.3`, `oxlint`. Para pruebas y comparación: `vitest` / `@testing-library/react` y sincronización dual de instancias MapLibre (o `@maplibre/maplibre-gl-compare`).

---

## 2. Auditoría Técnica de Funciones No Implementadas, Parciales y Deuda Crítica

Resultado de la auditoría de ingeniería inversa sobre el código fuente actual frente a la especificación `DOC-01-SCRUM-VISOR`:

### 2.1 Hallazgos Críticos de Backend y Gobernanza de Datos

| ID | Hallazgo Auditado en Código | Archivo y Líneas | Impacto y Regla Violada |
|---|---|---|---|
| **H-07** | `_get_db_session()` ejecuta `create_engine(settings.SYNC_DATABASE_URL)` en cada llamada estadística o de capas y solo ejecuta `session.close()` sin `engine.dispose()`. | `modules/probosque/backend/app/services/forest_service.py` (L219–L225) | Agotamiento del pool de conexiones en PostgreSQL bajo tráfico concurrente (`US-30`). |
| **H-06** | `GET /layers` es `async def` pero invoca `_fetch_live_tile_url()` con `urllib.request.urlopen(..., timeout=10)` síncrono, sin caché negativo y sin validar rango `2010–2025` en `year`. Además, `/stats/annual` y `/stats/transitions` aceptan `ge=1985`. | `modules/probosque/backend/app/api/v1/forest.py` (L64–L123)<br>`forest_service.py` (L354–L394) | Bloqueo del Event Loop de FastAPI y exposición de años fuera de la ventana MVP (`RN-02`, `US-30`). |
| **H-08** | Cualquier excepción de PostgreSQL o red se captura con `except Exception: pass` y retorna HTTP 200 con `data_status="pending_ingest"`. El cliente `forestApi.ts` hace lo mismo ante errores HTTP/red. | `forest_service.py` (L220–L225, L250–L308)<br>`frontend/src/features/forest-viewer/services/forestApi.ts` (L122–L187) | Caídas de BD o red se muestran al ciudadano como *"Municipio en cola de ingesta"* (`RN-08`, `HU-VIS-19`, `US-17`). |
| **H-12** | `alembic` está instalado en `pyproject.toml`, pero no existe `alembic.ini` ni carpeta de versiones. Las 6 tablas se crean con `table.create()` en `init_db_tables.py`. | `modules/probosque/backend/pyproject.toml` (L11)<br>`modules/probosque/pipelines/scripts/init_db_tables.py` (L36–L46) | Sin control de versiones de esquema para añadir tablas de transiciones y pérdida (`US-25`). |
| **H-15** | `test_get_layers` depende de red/BD en vivo sin mocks de fallo `503`, y el frontend tiene 0 pruebas automatizadas. | `modules/probosque/backend/tests/test_forest_endpoints.py` (L128–L139)<br>`frontend/package.json` | Riesgo de regresión en UI y fallos en CI sin red externa (`DoD-02`, `US-27`). |

### 2.2 Hallazgos de Rigor Científico, Licencias y Funcionalidad Parcial

| ID / HU | Función / Hallazgo Auditado | Archivo y Líneas | Brecha Detectada (As-Built vs. To-Be) |
|---|---|---|---|
| **H-10 / HU-VIS-13** | Rótulo `"Bosque Nativo Aprobado"` incluye plantaciones no nativas. | `frontend/src/features/forest-viewer/components/ForestStatsPanel.tsx` (L141, L290–L293) | Suma las clases `88`, `89`, `3` y `9` (`Plantación forestal`, `is_native_forest: false`). Debe titularse **"Cobertura Forestal Aprobada"** y desglosar nativo vs. plantación (`RN-03`, `RN-04`). |
| **H-09 / HU-VIS-17** | Texto estático `"Área sin nubes: 100% verificado"` y `nodata_area_ha = 0.0`. | `ForestStatsPanel.tsx` (L274–L276)<br>`ingest_mapbiomas_all_municipalities.py` (L258) | No evalúa la clase `27` (`No observado`). Debe calcular y mostrar `"Área sin observación (no-data): X ha (Y%)"` (`DoD-02`). |
| **H-11 / HU-VIS-18** | Licencias y versiones contradictorias en modal estático. | `frontend/src/features/forest-viewer/components/SourceMetadataModal.tsx` (L11, L53, L110)<br>`forestApi.ts` (L49, L67–L82) | Ignora `_metadata`; muestra `CC BY-SA 4.0` e `INEGI 2024` en vez de `CC BY 4.0` e `INEGI diciembre 2023`. Fallback tiene 14 clases en vez de 17 (`RN-11`). |
| **HU-VIS-08** | Leyenda flotante del mapa fija a 6 categorías. | `frontend/src/features/forest-viewer/components/ForestMap.tsx` (L553–L587) | Renderiza 6 clases estáticas en HTML. Debe alimentarse de las 17 clases oficiales de la capa activa y adaptarse al cambiar de indicador. |
| **H-26 / HU-VIS-20** | URL compartible no restaura el modo comparativo. | `frontend/src/features/forest-viewer/pages/ForestViewerPage.tsx` (L35–L46, L90–L102) | Escribe `compare=1&yearA=...&yearB=...` en la URL, pero al cargar la página inicializa `isCompareMode = false` sin leer `searchParams` ni validar rangos. |
| **UI-MOCK** | Desviaciones en encabezado y selector de años respecto a Mockups Sección 5. | `ViewerHeader.tsx` (L69–L76)<br>`ViewerSidebar.tsx` (L261–L271) | Persiste botón `"Acceso Institucional"` (`/login`) en lugar de `+ Centrar en Estado de México`; el selector temporal usa `<select>` en vez de cuadrícula 2010–2025. |

### 2.3 Funciones No Implementadas del Alcance MVP (Pendientes al 100%)

| ID / HU | Capacidad MVP Pendiente | Evidencia en Código Actual | Trabajo Requerido de Extremo a Extremo |
|---|---|---|---|
| **H-01 / HU-VIS-10** | **Cortinilla comparativa sincronizada (Año A vs. Año B)** | `ViewerSidebar.tsx` (L302–L357) activa `isCompareMode`, pero `ForestViewerPage.tsx` (L134) solo carga 1 capa y `ForestMap.tsx` (L467) solo muestra el texto `2010 vs 2025`. | Cargar capas ráster de `compareYearA` y `compareYearB`, sincronizar dos instancias MapLibre con divisor deslizable y mostrar bloque `"Contrastes detectados (Año A -> Año B)"`. |
| **HU-VIS-15** | **Gráfica de evolución histórica (2010–2025) y cambio neto** | `ForestStatsPanel.tsx` (L43) recibe los 16 años en `annualStats.series`, pero solo filtra `selectedYear`. | Construir vista/gráfica SVG 2010–2025, tabla anual accesible, cálculo de cambio neto (`ha` y `%` con regla de año base `0`/`null`) y selección de año por clic. |
| **H-03 / HU-VIS-12 / HU-VIS-11** | **Matriz de transiciones y resaltado de cambios (Año A -> Año B)** | No existe tabla `region_transition_stats` en `models/forest.py`. `get_transition_stats()` (`forest_service.py` L337) devuelve `[]`. `fetchTransitionStats` no se usa en UI. | Crear modelo `RegionTransitionStat`, migración Alembic, pipeline de ingesta, consulta en servicio, vista de matriz `origen -> destino` con reporte `no-data` y resaltado en mapa. |
| **H-02 / HU-VIS-09 / HU-VIS-16** | **Capa y gráfica de Pérdida Bruta de Cobertura Arbórea (Hansen GFC v1.13)** | Botón activo en `ViewerSidebar.tsx` (L225), pero `get_loss_stats()` y `get_layers()` devuelven `pending_ingest` con `null`, y `ForestStatsPanel.tsx` (L27–L29) ignora `_lossStats`. | Crear modelo/persistencia e ingesta Hansen v1.13 (2010–2025, umbral `>= 30%`), servir capa y serie desde PostgreSQL, y renderizar gráfica de barras anuales con descargo científico obligatorio (`RN-05`, `RN-06`). |

---

## 3. Plan de Ejecución Paso a Paso mediante Pull Requests Secuenciales

Cada Pull Request parte de `develop`, constituye un corte vertical verificable y mantiene el sistema desplegable.

```mermaid
flowchart TD
    subgraph S1["Sprint 1: Estabilidad Backend, Rigor Cientifico y Cierre Parciales"]
        PR1["PR #1: fix/visor-backend-resilience\n(Pool SQL, httpx async, rango 2010-2025, HTTP 503)"]
        PR2["PR #2: fix/visor-scientific-honesty\n(Cobertura Forestal Aprobada, clase 27 no-data, licencias)"]
        PR3["PR #3: feature/visor-ux-completeness\n(Leyenda 17 clases, alertas 503 en UI, URL compare, Mockups)"]
        PR1 --> PR2 --> PR3
    end

    subgraph S2["Sprint 2: Gobernanza Alembic, Cortinilla A vs B y Grafica Historica"]
        PR4["PR #4: chore/visor-alembic-governance\n(Alembic init + auditoria 126x16)"]
        PR5["PR #5: feature/visor-split-compare\n(HU-VIS-10: Cortinilla sincronizada Año A vs Año B)"]
        PR6["PR #6: feature/visor-historical-chart\n(HU-VIS-15: Grafica evolucion 2010-2025 y cambio neto)"]
        PR3 --> PR4 --> PR5 --> PR6
    end

    subgraph S3["Sprint 3: Transiciones, Perdida Hansen GFC y Endurecimiento Productivo"]
        PR7["PR #7: feature/visor-transitions\n(HU-VIS-11/12: Tabla region_transition_stats, pipeline y matriz UI)"]
        PR8["PR #8: feature/visor-hansen-loss\n(HU-VIS-09/16: Pipeline Hansen v1.13, capa y grafica de barras)"]
        PR9["PR #9: chore/visor-production-hardening\n(Contrato OpenAPI, Vitest frontend, Nginx/Docker multi-stage)"]
        PR6 --> PR7 --> PR8 --> PR9
    end

    subgraph S4["Post-MVP (Opcional - Epica 7)"]
        PR10["PR #10: feature/visor-post-mvp\n(HU-VIS-22/23/24: Exportacion CSV/PNG, poligonos y mosaicos RGB)"]
        PR9 --> PR10
    end
```

---

### FASE 1 (Sprint 1): Blindaje de Backend, Rigor Científico/Legal y Completitud de Vista Anual

#### PR #1: Estabilización de Pool SQL, Peticiones Asíncronas yPropagación Honesta de Errores HTTP 503
- **Rama:** `fix/visor-backend-resilience` (desde `develop`)
- **Título del PR / Commit:** `fix(visor-backend): stabilize db pool, async tile fetching, and honest 503 errors`
- **Trazabilidad:** `US-30`, `US-17`, `H-06`, `H-07`, `H-08`, `RN-02`, `RN-07`, `RN-08`, `HU-VIS-07`, `HU-VIS-19`
- **Archivos a modificar:**
  - `modules/probosque/backend/app/database.py`
  - `modules/probosque/backend/app/services/forest_service.py`
  - `modules/probosque/backend/app/api/v1/forest.py`
  - `modules/probosque/backend/app/schemas/forest.py`
  - `modules/probosque/backend/tests/test_forest_endpoints.py`
- **Checklist de implementación:**
  - [ ] Configurar un `sync_engine` y `SyncSessionLocal` singleton en `database.py` (o migrar las consultas de `forest_service.py` a `AsyncSessionLocal`), eliminando `create_engine()` dentro de `_get_db_session()`.
  - [ ] Reemplazar `urllib.request.urlopen` en `_fetch_live_tile_url` por `httpx.AsyncClient(timeout=8.0)` asíncrono, agregando caché positivo de 6 horas y caché negativo de 60 segundos para evitar bloquear el Event Loop cuando la API externa de MapBiomas tarde en responder.
  - [ ] Validar en `forest.py` que los parámetros `year`, `from_year` (`from`) y `to_year` (`to`) cumplan estrictamente `ge=2010, le=2025` en `/layers`, `/stats/annual`, `/stats/loss` y `/stats/transitions` (`RN-02`).
  - [ ] Separar el manejo de errores en `forest_service.py`:
    - Si la conexión o consulta a PostgreSQL lanza `SQLAlchemyError`, propagar excepción controlada que `forest.py` traduzca a `HTTPException(status_code=503, detail="Database service temporarily unavailable")`.
    - Si la base de datos responde correctamente pero la región aún no tiene filas ingeridas, devolver HTTP 200 con `data_status="pending_ingest"` y valores `None` (nunca `0.0`).
    - Si el proveedor externo de teselas falla y no hay respaldo válido en `raster_products`, devolver la capa con `status="unavailable"`.
  - [ ] Agregar pruebas unitarias con mocks en `test_forest_endpoints.py` cubriendo: rango de año inválido (`2009`, `2026` -> `422`), fallo de base de datos (`503`), fallo de proveedor de teselas (`status="unavailable"`) y región sin ingesta (`pending_ingest`).
- **Casos borde (Edge Cases):**
  - Peticiones concurrentes ráfaga al cambiar rápidamente entre los 16 años (2010–2025) sin agotar el pool de PostgreSQL.
  - Expiración del token de Google Earth Engine en `raster_products` cuando la API de MapBiomas no responde: debe marcarse `unavailable` sin bloquear la navegación cartográfica municipal.

---

#### PR #2: Honestidad Científica (Nativo vs. Plantación, Clase 27 No Observado) y Unificación Legal de Metadatos
- **Rama:** `fix/visor-scientific-honesty` (desde `develop`)
- **Título del PR / Commit:** `fix(visor-science): unify legal attributions, forest labels, and nodata metrics`
- **Trazabilidad:** `HU-VIS-13`, `HU-VIS-17`, `HU-VIS-18`, `US-20`, `US-18`, `H-09`, `H-10`, `H-11`, `H-23`, `RN-03`, `RN-04`, `RN-09`, `RN-11`
- **Archivos a modificar:**
  - `modules/probosque/pipelines/configs/data_sources.yaml`
  - `modules/probosque/pipelines/scripts/ingest_mapbiomas_all_municipalities.py`
  - `modules/probosque/backend/app/schemas/forest.py`
  - `modules/probosque/backend/app/services/forest_service.py`
  - `frontend/src/features/forest-viewer/types/forest.ts`
  - `frontend/src/features/forest-viewer/services/forestApi.ts`
  - `frontend/src/features/forest-viewer/components/ForestStatsPanel.tsx`
  - `frontend/src/features/forest-viewer/components/SourceMetadataModal.tsx`
- **Checklist de implementación:**
  - [ ] En `schemas/forest.py`, `forest_service.py` y `types/forest.ts`, enriquecer `AnnualStatsSeries` con `native_forest_ha`, `plantation_forest_ha` y `nodata_area_ha` (calculado a partir de la clase `27` `"No observado"` o del campo `nodata_area_ha` en BD), además de incluir banderas `is_native_forest` en `AnnualClassStat`.
  - [ ] En `ingest_mapbiomas_all_municipalities.py`, calcular `nodata_area_ha` extrayendo la superficie del `pixelValue == 27` en cada corte anual en lugar de fijar `0.0`.
  - [ ] En `ForestStatsPanel.tsx`:
    - Cambiar el título `"Bosque Nativo Aprobado"` por **"Cobertura Forestal Aprobada"** (`RN-03`, `RN-04`).
    - Mostrar el subtítulo explícito: `"Agrupación probosque-v1.0: bosque templado (88), selva seca (89), bosque húmedo tropical (3) y plantación forestal (9)"` con desglose de superficie nativa frente a plantación.
    - Sustituir `"Área sin nubes: 100% verificado"` por **"Área sin observación (no-data): {X} ha ({Y}%)"** calculado dinámicamente de la clase `27`.
  - [ ] En `SourceMetadataModal.tsx`:
    - Consumir dinámicamente la prop `metadata` recibida desde `GET /api/v1/forest/metadata`.
    - Unificar licencias y versiones en todo el sistema (`RN-11`): MapBiomas México Colección 1.0 (`CC BY 4.0`), Hansen GFC v1.13 (`CC BY 4.0`), INEGI Marco Geoestadístico (`Diciembre 2023` — Datos Abiertos) y mapas base (`Esri ArcGIS Online`).
  - [ ] En `forestApi.ts`, actualizar el objeto de fallback de `fetchForestMetadata()` con las **17 clases oficiales** completas (agregando `5` Manglar, `21` Mosaico de usos y `27` No observado) y licencia `CC BY 4.0`.
- **Casos borde (Edge Cases):**
  - Municipios donde la clase `27` (`No observado`) no aparece en los registros del año (debe reportarse `0.0 ha (0.0%)` calculado, no texto estático).
  - Municipios con `0 ha` de plantación forestal (`clase 9`) vs. municipios con presencia de plantaciones: la distinción entre bosque nativo y plantación debe mantenerse clara sin alterar la suma de `total_forest_approved_ha`.

---

#### PR #3: Leyenda Oficial Dinámica de 17 Clases, Avisos de Indisponibilidad en UI, Estado Completo en URL y Alineación de Mockups
- **Rama:** `feature/visor-ux-completeness` (desde `develop`)
- **Título del PR / Commit:** `feat(visor-ui): complete dynamic legend, error alerts, url state, and mockup alignment`
- **Trazabilidad:** `HU-VIS-08`, `HU-VIS-19`, `HU-VIS-20`, `H-02 (mitigación Sprint 1)`, `H-08 (UI)`, `H-26`, `DoD-01`
- **Archivos a modificar:**
  - `frontend/src/features/forest-viewer/pages/ForestViewerPage.tsx`
  - `frontend/src/features/forest-viewer/components/ForestMap.tsx`
  - `frontend/src/features/forest-viewer/components/ViewerHeader.tsx`
  - `frontend/src/features/forest-viewer/components/ViewerSidebar.tsx`
  - `frontend/src/features/forest-viewer/components/ForestStatsPanel.tsx`
  - `frontend/src/features/forest-viewer/services/forestApi.ts`
- **Checklist de implementación:**
  - [ ] **Leyenda oficial dinámica (`HU-VIS-08`):** En `ForestMap.tsx`, reemplazar las 6 categorías fijas por el renderizado dinámico de las categorías oficiales provenientes de `activeRasterLayer?.legend` / `metadata?.legend_classes`, adaptando automáticamente título, fuente y simbología cuando cambie `activeIndicator`.
  - [ ] **Comunicación honesta de errores (`HU-VIS-19`):** En `forestApi.ts`, preservar `data_status: 'unavailable'` cuando el backend responda HTTP `503` o falle la red. En `ForestStatsPanel.tsx` y `ForestMap.tsx`, presentar estados diferenciados para `"En cola de ingesta"` (`pending_ingest`) frente a `"Servicio temporalmente no disponible"` (`unavailable`) incluyendo botón `"Reintentar consulta"`.
  - [ ] **Restauración completa por URL (`HU-VIS-20`):** En `ForestViewerPage.tsx`, leer y sanitizar al inicio `region`, `year`, `indicator`, `compare`, `yearA`, `yearB` y `stats` (`expanded`). Si un año en la URL está fuera de `2010–2025` o `region` es inválido, aplicar fallback seguro (`15110`, `2025`) y mostrar aviso no intrusivo.
  - [ ] **Alineación con Prototipos UI/UX (`Sección 5.1` y `DoD-01`):**
    - En `ViewerHeader.tsx`, eliminar el botón `"Acceso Institucional"` (`/login`) y colocar el botón de acción pública `"+ Centrar en Estado de México"` conectado al encuadre estatal.
    - En `ViewerSidebar.tsx`, sustituir el `<select>` de año por la cuadrícula interactiva de 16 años (`2010` a `2025`, 4 columnas) conservando los botones rápidos `2010 · Línea base` y `2025 · Reciente` (Mockup Pantalla 3).
    - En `ViewerSidebar.tsx`, etiquetar el botón de Hansen GFC v1.13 como `"En preparación de ingesta"` (o mostrar estado informativo claro sin mantener métricas de MapBiomas) hasta que el PR #8 conecte sus datos reales (`DoD-01: Cero Stubs en UI`).
- **Casos borde (Edge Cases):**
  - URL compartida con `compare=1&yearA=2025&yearB=2010` (años iguales o invertidos) o `year=1999`: el sanitizador debe normalizar a `yearA=2010, yearB=2025` y `year=2025` sin romper el renderizado.

---

### FASE 2 (Sprint 2): Gobernanza Alembic, Cortinilla Comparativa Multitemporal y Gráfica Histórica

#### PR #4: Gobernanza de Esquema con Migraciones Alembic y Auditoría de Completitud `126 x 16`
- **Rama:** `chore/visor-alembic-governance` (desde `develop`)
- **Título del PR / Commit:** `chore(visor-db): initialize alembic migrations and 126x16 completeness audit`
- **Trazabilidad:** `US-25`, `US-23`, `H-12`, `RN-01`, `RN-02`, `RN-10`
- **Archivos a crear/modificar:**
  - `modules/probosque/backend/alembic.ini`
  - `modules/probosque/backend/alembic/env.py`
  - `modules/probosque/backend/alembic/script.py.mako`
  - `modules/probosque/backend/alembic/versions/0001_initial_forest_viewer_schema.py`
  - `modules/probosque/pipelines/scripts/audit_ingest_completeness.py`
- **Checklist de implementación:**
  - [ ] Inicializar Alembic en `modules/probosque/backend/` apuntando a `settings.SYNC_DATABASE_URL` y registrando los modelos de `app/models/forest.py` (`geo_regions`, `data_sources`, `land_cover_classes`, `raster_products`, `region_year_stats`, `processing_runs`).
  - [ ] Crear script CLI `audit_ingest_completeness.py` ejecutable con `uv run` que verifique en PostgreSQL:
    - Presencia de las 126 regiones oficiales (`15` estatal + `15001` a `15125`).
    - Cobertura de los 16 años (`2010` a `2025`) por cada región (`2,016` combinaciones región-año).
    - Ausencia de duplicados gracias a `uq_region_year_class_version` y reporte JSON/consola de cualquier brecha.
- **Casos borde (Edge Cases):**
  - Ejecución de `alembic upgrade head` sobre una base de datos que ya fue inicializada previamente con `init_db_tables.py` (soportar verificación idempotente o `alembic stamp head`).

---

#### PR #5: Comparación Visual Multitemporal mediante Cortinilla Sincronizada (`HU-VIS-10`)
- **Rama:** `feature/visor-split-compare` (desde `develop`)
- **Título del PR / Commit:** `feat(visor-compare): implement synchronized split-screen map comparator (HU-VIS-10)`
- **Trazabilidad:** `HU-VIS-10`, `US-08`, `H-01`, `CAP-17`, `RF-11` (Mockup Pantalla 4)
- **Archivos a modificar:**
  - `frontend/src/features/forest-viewer/pages/ForestViewerPage.tsx`
  - `frontend/src/features/forest-viewer/components/ForestMap.tsx`
  - `frontend/src/features/forest-viewer/components/ViewerSidebar.tsx`
  - `frontend/src/features/forest-viewer/components/ForestStatsPanel.tsx`
- **Checklist de implementación:**
  - [ ] En `ForestViewerPage.tsx`, cuando `isCompareMode === true`, cargar en paralelo las especificaciones de capa ráster para `compareYearA` (`layerYearA`) y `compareYearB` (`layerYearB`).
  - [ ] En `ForestMap.tsx`, implementar el comparador multitemporal sincronizado:
    - Instanciar un segundo lienzo MapLibre superpuesto para `compareYearB` recortado dinámicamente mediante `clip-path: inset(0 0 0 ${sliderPct}%)` (o contenedor dual sincronizado), manteniendo una manija central táctil/arrastrable en color `#E0643A` (Terracota Resina) con etiquetas flotantes `Año A (Izquierda)` y `Año B (Derecha)`.
    - Sincronizar bidireccionalmente los eventos `move`, `zoom`, `pitch`, `bearing`, cambio de mapa base (`carto_dark`, `carto_positron`, `satellite`), opacidad ráster y selección/resaltado de municipio entre ambos mapas.
    - Al desactivar `isCompareMode`, desmontar limpiamente la instancia secundaria de MapLibre liberando contextos WebGL y restaurar la vista simple sin parpadeos ni desalineación.
  - [ ] En `ViewerSidebar.tsx` y `ForestStatsPanel.tsx`, calcular a partir de `annualStats.series` los deltas entre `compareYearA` y `compareYearB` y renderizar el bloque **"Contrastes detectados ({yearA} -> {yearB})"** (variación de hectáreas de cobertura forestal aprobada y top clases con mayor cambio positivo/negativo, conforme al Mockup Pantalla 4).
- **Casos borde (Edge Cases):**
  - Arrastre de la cortinilla en pantallas táctiles (móvil/tableta) sin disparar paneo accidental del mapa (`touch-action: none` en el control deslizante).
  - Redimensionamiento de ventana o apertura/cierre del panel inferior con el modo comparativo activo (`ResizeObserver` actualizando ambos mapas y el `clip-path`).
  - Cambio de mapa base o de municipio mientras la cortinilla está activa: ambos mapas deben ejecutar `fitBounds` al unísono.

---

#### PR #6: Gráfica del Historial de Evolución Forestal y Cambio Neto 2010–2025 (`HU-VIS-15`)
- **Rama:** `feature/visor-historical-chart` (desde `develop`)
- **Título del PR / Commit:** `feat(visor-stats): add 2010-2025 historical evolution chart and net change (HU-VIS-15)`
- **Trazabilidad:** `HU-VIS-15`, `CAP-19`, `RF-14`, `RN-02`, `RN-03`
- **Archivos a crear/modificar:**
  - `frontend/src/features/forest-viewer/components/ForestEvolutionChart.tsx` (nuevo componente modular)
  - `frontend/src/features/forest-viewer/components/ForestStatsPanel.tsx`
- **Checklist de implementación:**
  - [ ] Crear `ForestEvolutionChart.tsx` bajo el sistema visual PROBOSQUE Claymorfismo (`#F4F1EA`, `#355044`, `#E0643A`, tipografías `Outfit` y `Plus Jakarta Sans`):
    - Gráfica SVG responsiva de serie temporal continua para los 16 cortes anuales (`2010` a `2025`), mostrando por defecto `"Cobertura Forestal Aprobada"` y permitiendo filtrar cualquiera de las clases presentes en el territorio.
    - Tarjetas/indicadores de resumen del periodo (`2010 vs. 2025` o `compareYearA vs. compareYearB`): superficie inicial, superficie final, cambio neto absoluto en hectáreas (`final - inicial`) y variación porcentual relativa.
    - Cumplimiento estricto del criterio Gherkin 3 de `HU-VIS-15`: si la superficie en el año base es `0` o `null`, mostrar `"No aplica / No disponible"` en la variación porcentual (jamás `0%`, `Infinity` ni `NaN`).
    - Interacción directa: al hacer clic sobre cualquier punto/año de la gráfica (2010–2025), invocar `onChangeYear(year)` para sincronizar el mapa y el panel con ese corte anual.
    - Vista conmutable a tabla de datos accesible con las 16 filas anuales para lectura exacta.
  - [ ] Integrar `ForestEvolutionChart` dentro de la sección expandida de `ForestStatsPanel.tsx` mediante pestañas de navegación (`"Desglose por categoría"`, `"Evolución histórica 2010–2025"`).
- **Casos borde (Edge Cases):**
  - Series con algún año intermedio en `null` (pendiente de ingesta): la gráfica debe interrumpir el segmento o marcar el punto sin dato en vez de graficarlo como `0 ha`.

---

### FASE 3 (Sprint 3): Matriz de Transiciones, Pérdida Bruta Arbórea (Hansen GFC) y Cierre Productivo

#### PR #7: Matriz de Transiciones de Uso del Suelo y Resaltado de Cambios (`HU-VIS-12`, `HU-VIS-11`)
- **Rama:** `feature/visor-transitions` (desde `develop`)
- **Título del PR / Commit:** `feat(visor-transitions): add land cover transition matrix and change highlight (HU-VIS-11, HU-VIS-12)`
- **Trazabilidad:** `HU-VIS-12`, `HU-VIS-11`, `H-03`, `CAP-18`, `CAP-21`, `RF-12`, `RN-15`
- **Archivos a crear/modificar:**
  - `modules/probosque/backend/app/models/forest.py`
  - `modules/probosque/backend/alembic/versions/0002_add_region_transition_stats.py`
  - `modules/probosque/backend/app/schemas/forest.py`
  - `modules/probosque/backend/app/services/forest_service.py`
  - `modules/probosque/pipelines/scripts/ingest_mapbiomas_transitions.py`
  - `modules/probosque/backend/tests/test_forest_endpoints.py`
  - `frontend/src/features/forest-viewer/components/ForestTransitionMatrix.tsx` (nuevo)
  - `frontend/src/features/forest-viewer/components/ForestStatsPanel.tsx`
  - `frontend/src/features/forest-viewer/components/ForestMap.tsx`
- **Checklist de implementación:**
  - [ ] Crear modelo SQLAlchemy `RegionTransitionStat` (`region_transition_stats`) en `models/forest.py` con campos: `id`, `region_id`, `source_id`, `year_from`, `year_to`, `class_from`, `class_to`, `area_ha`, `valid_common_area_ha`, `excluded_nodata_ha`, `processing_version`, y llave única `(region_id, source_id, year_from, year_to, class_from, class_to, processing_version)`.
  - [ ] Generar migración Alembic `0002_add_region_transition_stats.py` y script ETL `ingest_mapbiomas_transitions.py` para ingerir transiciones de MapBiomas México Colección 1.0 (priorizando el corte `2010 -> 2025` y pares principales).
  - [ ] Implementar la consulta real en `forest_service.get_transition_stats(region_id, year_from, year_to)` devolviendo las celdas `class_from -> class_to` con colores, nombres oficiales y el área excluida por `no-data`.
  - [ ] Construir `ForestTransitionMatrix.tsx` en el panel expandido de estadísticas:
    - Mostrar tabla/matriz de flujos `Clase Origen (Año A) -> Clase Destino (Año B)` ordenada por magnitud de cambio en hectáreas.
    - Reportar explícitamente el área común válida y el área excluida por falta de observación (`no-data`), sin sumar `no-data` como pérdida forestal.
    - Bloquear en UI consultas con `año_inicial >= año_final` mostrando mensaje explicativo claro.
  - [ ] En `ForestMap.tsx`, permitir activar el resaltado cartográfico de cambios entre `year_from` y `year_to` (`HU-VIS-11`), distinguiendo en la leyenda áreas con cambio, sin cambio y sin observación.
- **Casos borde (Edge Cases):**
  - Selección en UI donde el usuario coloca `compareYearA >= compareYearB` (por ejemplo `2025` y `2020`): el componente debe impedir la petición inválida `/stats/transitions` y ofrecer un botón para invertir automáticamente los años (`2020 -> 2025`).

---

#### PR #8: Indicador y Gráfica de Pérdida Bruta de Cobertura Arbórea — Hansen GFC v1.13 (`HU-VIS-09`, `HU-VIS-16`)
- **Rama:** `feature/visor-hansen-loss` (desde `develop`)
- **Título del PR / Commit:** `feat(visor-hansen): ingest and render gross tree cover loss layer and chart (HU-VIS-09, HU-VIS-16)`
- **Trazabilidad:** `HU-VIS-09`, `HU-VIS-16`, `H-02`, `CAP-16`, `RF-13`, `RN-05`, `RN-06`
- **Archivos a crear/modificar:**
  - `modules/probosque/backend/app/models/forest.py`
  - `modules/probosque/backend/alembic/versions/0003_add_region_loss_stats.py`
  - `modules/probosque/backend/app/services/forest_service.py`
  - `modules/probosque/pipelines/scripts/ingest_hansen_tree_loss.py`
  - `modules/probosque/backend/tests/test_forest_endpoints.py`
  - `frontend/src/features/forest-viewer/components/ForestStatsPanel.tsx`
  - `frontend/src/features/forest-viewer/components/ViewerSidebar.tsx`
  - `frontend/src/features/forest-viewer/components/ForestMap.tsx`
- **Checklist de implementación:**
  - [ ] Añadir modelo `RegionLossStat` (`region_loss_stats`) con migración Alembic `0003_add_region_loss_stats.py` para almacenar por `(region_id, source_id, year, canopy_threshold_pct, processing_version)` las hectáreas anuales de pérdida bruta de dosel arbóreo (`gross_tree_cover_loss_ha`).
  - [ ] Crear pipeline `ingest_hansen_tree_loss.py` para registrar la fuente `hansen_gfc` (v1.13, umbral `>= 30%`), las series anuales `2010–2025` por región y el producto ráster en `raster_products`.
  - [ ] Actualizar `forest_service.get_loss_stats()` y `forest_service.get_layers(indicator="tree_cover_loss")` para leer los registros reales desde PostgreSQL.
  - [ ] En `ForestStatsPanel.tsx`, utilizar `activeIndicator` y `lossStats`:
    - Cuando `activeIndicator === 'tree_cover_loss'`, reemplazar la vista de stock MapBiomas por la vista exclusiva de **Pérdida Bruta de Cobertura Arbórea (Hansen GFC v1.13)** (`RN-05`: prohibido sumar o restar con MapBiomas).
    - Renderizar la gráfica de barras anuales `2010–2025` en hectáreas (`HU-VIS-16`), la pérdida del año seleccionado, el acumulado `2010–2025` y el aviso científico obligatorio (`RN-06`: umbral `>= 30%` y aclaración de que pérdida bruta de dosel no equivale a deforestación neta ni cambio de uso definitivo).
- **Casos borde (Edge Cases):**
  - Alternancia rápida entre `"Cobertura y Uso del Suelo"` (MapBiomas) y `"Pérdida de Cobertura Arbórea"` (Hansen): la leyenda del mapa, la capa ráster activa y el panel inferior deben cambiar de manera atómica sin mezclar unidades ni etiquetas.

---

#### PR #9: Sincronización de Contrato OpenAPI, Suite de Pruebas Frontend y Endurecimiento Docker/Nginx
- **Rama:** `chore/visor-production-hardening` (desde `develop`)
- **Título del PR / Commit:** `chore(visor-release): sync openapi contract, add frontend test suite, and harden nginx/docker`
- **Trazabilidad:** `US-28`, `US-27`, `H-15`, `DoD-01`, `DoD-02`, `AGENTS.md` (Sección 3)
- **Archivos a crear/modificar:**
  - `contracts/probosque/openapi.json`
  - `frontend/package.json`
  - `frontend/src/features/forest-viewer/__tests__/ForestViewer.test.tsx`
  - `frontend/Dockerfile`
  - `infra/nginx/nginx.conf`
- **Checklist de implementación:**
  - [ ] Exportar y actualizar `contracts/probosque/openapi.json` desde la aplicación FastAPI de `modules/probosque/backend`, verificando que incluya las 9 rutas `/api/v1/forest/*` y sus esquemas Pydantic actualizados.
  - [ ] Configurar Vitest y React Testing Library en `frontend/` y añadir pruebas unitarias/integración para:
    - Renderizado sin login en `/visor` y carga por defecto de Valle de Bravo (`15110`, `2025`).
    - Rótulo `"Cobertura Forestal Aprobada"`, desglose de clases y cálculo de área sin observación (`clase 27`).
    - Manejo visual diferenciado entre `pending_ingest` y `unavailable` (HTTP 503).
    - Restauración de parámetros URL (`region`, `year`, `indicator`, `compare`, `yearA`, `yearB`).
    - Separación de paneles y avisos científicos al activar `tree_cover_loss`.
  - [ ] Actualizar `frontend/Dockerfile` con stage de producción (`npm run build` + Nginx alpine) y configurar caché para GeoJSON/metadatos y rate limiting para `/api/v1/forest/*` en `infra/nginx/nginx.conf`.
- **Casos borde (Edge Cases):**
  - Rutas SPA directas en Nginx (`/visor?region=15110&compare=1&yearA=2010&yearB=2025`) que deben resolver a `index.html` mediante `try_files $uri $uri/ /index.html` sin devolver `404` en recarga de navegador.

---

### FASE 4 (Post-MVP — Opcional / Épica 7): Capacidades de Fase Posterior

#### PR #10: Exportación CSV/PNG con Trazabilidad, Polígonos de Usuario y Mosaicos Ópticos RGB
- **Rama:** `feature/visor-post-mvp` (desde `develop`)
- **Título del PR / Commit:** `feat(visor-post-mvp): add csv/png export, custom polygon query, and optical rgb layers`
- **Trazabilidad:** `HU-VIS-22`, `HU-VIS-23`, `HU-VIS-24`
- **Alcance resumido:**
  - [ ] `HU-VIS-22`: Descarga de serie estadística anual/transiciones en CSV y captura del mapa en PNG incluyendo pie de metadatos (región, años, fuente, versión `probosque-v1.0` y licencia).
  - [ ] `HU-VIS-23`: Herramienta de dibujo/carga de polígono personalizado validado dentro del perímetro del Estado de México (`15`) y límite máximo de hectáreas.
  - [ ] `HU-VIS-24`: Capa opcional de mosaicos satelitales ópticos RGB anuales (Landsat 2010–2016 / Sentinel-2 2017–2025) con nota de uso exclusivamente interpretativo.

---

## 4. Protocolo de Verificación y Comandos por Pull Request

Antes de abrir o fusionar cada PR hacia `develop`, se debe ejecutar y comprobar la siguiente batería de validación:

1. **Pruebas Automatizadas de Backend (exclusivamente con `uv`):**
   ```powershell
   uv run --directory modules/probosque/backend pytest -v
   ```
2. **Verificación de Tipos y Linter en Frontend:**
   ```powershell
   npm --prefix frontend run lint
   npm --prefix frontend run build
   ```
3. **Control de Calidad DoD (`DOC-01-SCRUM-VISOR` Sección 3.4):**
   - `DoD-01`: Cero controles o botones expuestos en `/visor` sin flujo operativo completo.
   - `DoD-02`: Cero métricas científicas hardcodeadas, cero emojis en código/UI/commits, y mensajes de commit bajo Conventional Commits 1.0.
