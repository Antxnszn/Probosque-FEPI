# Resultados y límites de verificación

## Línea base del 16 de diciembre de 2026

| Bloque | Resultado previo | Evidencia y alcance |
|---|---|---|
| Convocatorias | 12 aprobadas | SQLite, publicación, anexos, fechas y roles |
| Expediente Digital | 131 aprobadas | SQLite, contratos, comité, expediente, visita, superficie, cierre y permisos |
| Dictaminación | 2 aprobadas | Salud y 501 |
| Formalización y Seguimiento | 2 aprobadas | Salud y 501 |
| Métricas y Cierre | 2 aprobadas | Salud y 501 |
| Orquestador | 18 aprobadas | Cuentas, fechas, sesión y reenvíos |
| Auditoría local | 5 aprobadas | Solo `tests/test_architecture.py`, incluye igualdad con el CSV original |
| Frontend | 4 ejecutores aprobados | Home 3/3, visor 12/12, comprobaciones de convocatoria e informe. Se repitió con WebSocket de Vite permitido tras aviso EPERM |
| Compilación frontend | Fallo preexistente | TS2345 en especiesVisita:57, TS6133 en Formalizacion:13–16,34 y ListasVista:90, TS2722 en Solicitudes:2416–2417,2473–2474 |
| Migraciones nuevas bases | 6 aprobadas | PostgreSQL 16, PostGIS en Expediente, revisión y tablas leídas por SQL. No se probó una base productiva actualizada |
| Seed de demostración | Fallo preexistente | `infra/seed_demo.py:97`, POST de la sexta convocatoria, 422 por segunda CC. Cinco anexos confirmados por SQL, uno por programa |
| Playwright de demo | 36 aprobadas y 3 fallidas de 39 | Tiempo agotado buscando DEMO-PREDIO, Dictamen jurídico y Resultado del apoyo en HU-01/09, HU-13–18 y HU-20/21. Los casos dependen de la parte de la precarga que no se alcanzó |
| Otros E2E y visor externo | No ejecutados en este corte | Ningún dato del usuario, ningún resultado de conformidad normativa |

Se ejecutó `uv sync --no-install-project --python 3.12` por copia temporal del pyproject y `uv run --no-sync --directory services/<servicio> python -m pytest -q -p no:cacheprovider --tb=short` con UV_PROJECT_ENVIRONMENT propio y archivos temporales. La repetición de las 167 pruebas con perfilado de llamadas sirve para 04 y 07. No se suma por segunda vez. Se usaron CPython 3.12.13, uv 0.13.15, Node 22.23.5 y el package-lock del checkout. Los comandos del frontend fueron `npm --prefix frontend ci --offline --no-audit --no-fund --ignore-scripts`, `npm --prefix frontend test` y `npm --prefix frontend run build`.

Se comparan métodos, parámetros, modelos transitivos, códigos y contenido documentado con `PYTHONHASHSEED=0` para estabilizar los operationId de los marcadores multimétodo. FastAPI ya advertía del identificador repetido en esos marcadores. La igualdad de esquemas no cubre los cuerpos declarados como dict ni la autorización en tiempo de ejecución.

## Extracción común

La prueba de libro se ejecutó antes y después de la extracción. Pasaron los siete casos de `test_presupuesto.py`, incluidos los cinco programas, coincidencia entre lectores, conflicto de segunda bolsa, límite de recorte y reversión de una publicación. Resultado de los bloques 138 aprobadas en Expediente y 22 en Convocatorias. Los esquemas permanecieron iguales tras extraer los contratos.

Se compararon 300 entradas por cada uno de los cinco códigos, semilla 67201, contra una exportación Git del commit inicial. Incluyeron documentos, resumen y límites de superficie, paquete, CLABE, anexos, Navidad y campos de visita. Los resultados y rechazos serializados coincidieron en los 1500 casos antes de extraer variantes. Esta comparación es técnica y no garantiza cobertura exhaustiva.

## Primeras extracciones

Convocatorias pasó 22 pruebas. Expediente pasó 138 tras centralizar el libro y 138 tras extraer los requisitos, una vez conectado el campo `tecnicos` ausente en el primer intento. Para comparar con `67201f3` se ejecutaron 300 entradas deterministas por programa (semilla 67201) sobre requisitos, resumen y límite de superficie, paquete, CLABE, anexos, Navidad y visita. Coincidieron los valores y mensajes de rechazo en las 1500 entradas. Es una prueba diferencial con datos de ensayo, sin valor normativo.

PostgreSQL aislado confirmó `20261206_0004` en Orquestador, `20261212_0009` en Convocatorias, `20261216_0038` en Expediente y `20261102_0002` en cada uno de los otros tres servicios.

### Corte antes de redistribuir

Pasaron 169 pruebas de Expediente, incluidas las políticas de periodo. Las seis exportaciones OpenAPI y los seis inventarios de tabla y columnas de SQLAlchemy se compararon byte a byte con la base. Coincidieron todos. Un error transitorio de importación y su resolución se detallan en 00.

### Métricas

Pasaron 13 pruebas del proveedor, 10 de errores de transporte y la prueba de cierre a través de dos aplicaciones independientes. Se cotejaron 101 respuestas completas del indicador UIPPE, con lotes de 0 a 100 expedientes (5050 registros sintéticos, semilla 67201), frente a `67201f3`. Coincidencia byte a byte de JSON ordenado, SHA-256 `4b74316d953a3b5fb6dd7f2e26718da5be3f68500434f7659bb062489dd3a31a`.

### Formalización y Seguimiento

Se aprobaron 26 pruebas del proveedor y 181 del consumidor, entre ellas los escenarios existentes de órdenes, avisos, expediente, contrato y cierre. Los lotes de ministraciones y adhesión pasaron por el proveedor ASGI real. Sobre 300 combinaciones por programa coinciden pagos, renglones, motivos, plazos, hechos y segunda ministración con y sin marca de lista (semilla 10111), SHA-256 `41a644adba840c26f67077492e76c862a1f9b4a3492fbfbdfbc5c60aedc07757`. Los módulos de aplicación afectados pasaron Ruff F401, F811 y F821.

### Dictaminación

Comparación del commit inicial con los servicios independientes mediante ASGI. Coincidieron los 16 conjuntos de resultados permitidos, los 60 acuses (hash del PDF o código y mensaje de rechazo) y 250 evaluaciones técnicas (código, mensaje, estado, marca y JSON guardado, excluida la fecha de ejecución). Semilla 61294 y huella `fb7431ee4ccb7d9c9f17ecf90e47f6e453f33e67df9059d6a3914dd210d20a36`. Pasaron 21 pruebas del propietario y 181 del consumidor.

### Publicación transaccional

Pasaron 13 casos de `test_publicacion_listas.py` y `test_presupuesto.py`. El primer intento de la prueba de publicación usó una hectárea sin tope atribuido y recibió 422 en las cinco claves. Se mantuvo un caso negativo para el tope cero y se estableció superficie factible de una hectárea en el caso positivo. El segundo intento confirmó PDF, historial de vigencias, partida, audiencia, rol, repetición 409, rechazo 422, referencia inexistente 404 y servicio caído 503. Se compararon filas y archivos tras cada rechazo.
