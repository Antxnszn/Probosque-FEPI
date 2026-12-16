# Inventario de componentes

Corte de código en `67201f3`. Los números de línea identifican el origen. Se contaron métodos HTTP, incluidos los marcadores de sistema. Las cuatro rutas automáticas de documentación de FastAPI en cada aplicación quedan fuera.

| Servicio | Módulos Python de app | Modelos ORM | Revisiones Alembic | Archivos de pruebas | Rutas distintas | Métodos montados | Declarados sin montar |
| --- | --- | --- | --- | --- | --- | --- | --- |
| convocatorias | 8 | 4 | 9 | 2 | 14 | 23 | 0 |
| expediente-digital | 30 | 15 | 35 | 15 | 82 | 99 | 12 |
| dictaminacion | 7 | 3 | 2 | 1 | 3 | 7 | 6 |
| formalizacion-seguimiento | 7 | 4 | 2 | 1 | 3 | 7 | 7 |
| metricas-cierre | 7 | 3 | 2 | 1 | 3 | 7 | 8 |
| orquestador | 10 | 2 | 4 | 7 | 103 | 126 | 0 |
| platform-api | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Persistencia y migraciones

Las tablas adicionales `alembic_version` y `metadato_servicio` se observaron en cada base de prueba. PostGIS añade `spatial_ref_sys` en Expediente. Las versiones de archivo y el head de Alembic se informan por separado porque la cadena tiene bifurcaciones y saltos.

### convocatorias

Modelos de `app/modelos.py` y número de columnas declaradas

`convocatoria` (13) | `convocatoria_programa` (3) | `documento_pedido` (3) | `anexo` (7)

Revisiones en `alembic/versions/`

- `20261101_0001_metadato_servicio.py`
- `20261102_0002_convocatoria.py`
- `20261102_0003_convocatoria_anio.py`
- `20261102_0004_auditoria.py`
- `20261123_0005_tipo_convocatoria.py`
- `20261129_0006_reglas.py`
- `20261206_0007_origen_anexo.py`
- `20261208_0008_programa_unico.py`
- `20261212_0009_convocatorias_historicas.py`

Pruebas preexistentes

`test_bloque_ii.py`, `test_salud.py`

### expediente-digital

Modelos de `app/modelos.py` y número de columnas declaradas

`solicitud` (51) | `firma_solicitante` (3) | `documento_solicitud` (9) | `resolucion_comite` (12) | `contrato_expediente` (7) | `compromiso` (7) | `entrega_aviso` (9) | `pedido_pago` (14) | `visita_seguimiento` (10) | `reintegro_caso` (17) | `persona_solicitud` (32) | `refrendo` (4) | `queja` (8) | `movimiento_presupuesto` (12) | `archivo_guardado` (6)

Revisiones en `alembic/versions/`

- `20261101_0001_metadato_servicio.py`
- `20261102_0002_solicitud.py`
- `20261102_0003_personas.py`
- `20261123_0004_solicitud_2026.py`
- `20261125_0005_comprobante.py`
- `20261130_0006_solicitud_formato.py`
- `20261130_0007_certificado.py`
- `20261130_0008_datos_tecnicos.py`
- `20261130_0009_dictamen_juridico.py`
- `20261202_0010_prefolio.py`
- `20261202_0011_revision_documentos.py`
- `20261202_0012_folio_unico.py`
- `20261202_0013_dictamen_tecnico.py`
- `20261203_0014_resolucion_comite.py`
- `20261203_0015_contrato.py`
- `20261204_0016_entrega.py`
- `20261204_0017_informe.py`
- `20261204_0018_informe_correccion.py`
- `20261204_0019_cierre.py`
- `20261204_0020_clabe.py`
- `20261206_0021_resolucion_por_solicitud.py`
- `20261208_0022_firma_solicitante.py`
- `20261208_0023_y_calle.py`
- `20261209_0024_validacion_superficie.py`
- `20261209_0025_unir_revisiones.py`
- `20261209_0026_cita_visita.py`
- `20261209_0027_informe_visita.py`
- `20261213_0031_revision_presente.py`
- `20261214_0032_publicacion_posterior.py`
- `20261215_0033_presupuesto.py`
- `20261215_0034_datos_bancarios.py`
- `20261215_0035_pedido_pago.py`
- `20261215_0036_seguimiento.py`
- `20261215_0037_reintegro.py`
- `20261216_0038_medicion_visita.py`

Pruebas preexistentes

`test_bandejas_coordinacion_tecnica.py`, `test_cierre.py`, `test_comite.py`, `test_entregas.py`, `test_formalizacion.py`, `test_formato_501.py`, `test_informe.py`, `test_informe_visita.py`, `test_pedidos.py`, `test_requisitos_documentales.py`, `test_revision_documental.py`, `test_salud.py`, `test_validacion_superficie.py`, `test_verificacion.py`, `test_visita_tecnica.py`

### dictaminacion

Modelos de `app/modelos.py` y número de columnas declaradas

`dictamen_juridico` (7) | `dictamen_tecnico` (7) | `resolucion` (7)

Revisiones en `alembic/versions/`

- `20261101_0001_metadato_servicio.py`
- `20261102_0002_dictamen.py`

Pruebas preexistentes

`test_salud.py`

### formalizacion-seguimiento

Modelos de `app/modelos.py` y número de columnas declaradas

`contrato` (6) | `ministracion` (9) | `seguimiento_documento` (6) | `informe` (8)

Revisiones en `alembic/versions/`

- `20261101_0001_metadato_servicio.py`
- `20261102_0002_formalizacion.py`

Pruebas preexistentes

`test_salud.py`

### metricas-cierre

Modelos de `app/modelos.py` y número de columnas declaradas

`cierre` (7) | `archivo_expediente` (6) | `queja` (7)

Revisiones en `alembic/versions/`

- `20261101_0001_metadato_servicio.py`
- `20261102_0002_cierre.py`

Pruebas preexistentes

`test_salud.py`

### orquestador

Modelos de `app/modelos.py` y número de columnas declaradas

`cuenta` (9) | `aviso` (5)

Revisiones en `alembic/versions/`

- `20261101_0001_metadato_servicio.py`
- `20261102_0002_cuentas.py`
- `20261102_0003_cuenta_activa.py`
- `20261206_0004_arranque_unico.py`

Pruebas preexistentes

`test_comite.py`, `test_cuentas_bloque_i.py`, `test_fechas_convocatorias.py`, `test_requisitos_documentales.py`, `test_revision_documental.py`, `test_salud.py`, `test_visita_tecnica.py`

## Histórico y contratos

En `platform-api/app/modules` solo hay seis README relativos a cierre, convocatorias, dictaminación, expedientes, operación y seguimiento. No se encontró proceso Python, importación de esos módulos, contenedor ni consumidor en el frontend. La documentación antigua se conserva.

Contratos iniciales registrados en `contracts/<servicio>/openapi.json` y operaciones descubiertas en el proceso FastAPI. El subsistema PROBOSQUE conserva `contracts/probosque/openapi.json`.

| Servicio | Métodos JSON inicial | FastAPI inicial | FastAPI posterior | Router de app activo, sin main |
| --- | --- | --- | --- | --- |
| convocatorias | 2 | 23 | 23 | negocio.py |
| expediente-digital | 2 | 99 | 99 | cierre.py, comite.py, entregas.py, formalizacion.py, pedidos.py, presupuesto.py, reintegro.py, seguimiento.py, solicitudes.py |
| dictaminacion | 2 | 7 | 7 |  |
| formalizacion-seguimiento | 2 | 7 | 7 |  |
| metricas-cierre | 2 | 7 | 7 |  |
| orquestador | 5 | 126 | 126 | convocatorias_proxy.py, solicitudes_proxy.py, tramite.py |
