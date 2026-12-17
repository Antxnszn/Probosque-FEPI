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

### Compilación y compatibilidad de la interfaz

`npm --prefix frontend run build` terminó con código 0 tras resolver los once diagnósticos previos. Permanece el aviso de Vite sobre el tamaño del bundle. `npm --prefix frontend test` volvió a pasar Home 3/3, visor 12/12, Convocatorias e Informe. Se conserva el resultado fallido del build de la base para distinguir esta corrección.

### Repetición tras reanudar

En el proyecto aislado de Compose, antes de agregar propuestas, `e2e` reprodujo el resultado de 36/39. Las últimas 22 líneas de ambos informes fueron iguales, incluidos los tres selectores agotados. La base seguía sin solicitudes. Se mantienen abiertos los hallazgos del entorno de demostración.

### Propuestas de lista

Formalización aprobó 40 casos, incluidos los extremos 7, 95 y 250 ha, empate de cuenca, modalidad mixta, Navidad con y sin componentes monetarios, importes sin redondear, emisor y duplicados. Las 1500 comparaciones de pagos siguen coincidiendo después de compartir la tabla de cuotas.

Dictaminación aprobó 37 casos, con 16 de propuestas. Se probaron mínimos en el borde, cuota ausente, primer importe que no cabe, preferencia y desempate de los cinco programas, quórum y audiencia, contratos, estado y duplicación. Las 326 comparaciones de dictamen y acuse siguen coincidiendo.

Se capturaron 101 lotes de 0 a 100 filas repartidas entre los cinco programas con semilla 67201. Al comparar 505 tableros y 5050 renglones con las funciones transpiladas del original no hubo diferencias en orden, explicaciones, montos, mínimos, cortes, saldo ni renglones de publicación. Los identificadores de asientos, mayorías y el indicador de reglamento coincidieron. Expediente pasó los 14 casos de propuestas y Orquestador los cuatro de autorización y filtro. Se comprobaron exclusión de datos de identidad en los envíos, 401, 403, errores de servicio, referencias, caso de saldo distinto del techo tras publicar y lectura sin escrituras.

### Integración por red y navegador

Antes de cada alta se confirmó el proyecto de Compose `fepi-ref-67201f3-fgdm2ste`. No se arrancó el entorno principal. Tras las cinco convocatorias creadas por el seed original, `infra/pruebas/recorrido_aislado.py --concurrencia` obtuvo 201 y 409 con dos altas concurrentes por la misma cantidad inicial de CC y una sola fila adicional. Se comprobaron identidades, 401 y 403, saldo y techo por rol, programa inexistente y los tres proveedores por HTTP. Con `--expedientes CC PSA RHF PS MFS` se tramitaron cinco casos con PDF de ensayo por la API. Se descargaron los dos formatos de cada expediente y se verificaron la recepción, el informe de campo o gabinete, los dos dictámenes y las propuestas con convocatoria.

Playwright con `infra/pruebas/listas_aisladas.cjs --publicar` verificó los cinco programas en los dos roles, ajustes CC de 2.5 y 3 ha, firma local y el acuse de cada sesión. En el primer intento Playwright leyó cero bytes del cuerpo PDF. El segundo agotó la espera al cargar el visor sin pantalla. El tercero inspeccionó los primeros cuatro bytes del Blob real que recibió el visor, sin sustituir el contenido ni la respuesta HTTP. Los cinco eran PDF. Se publicaron las cinco primeras listas de demostración. El acuerdo y número de beneficiarios en Convocatorias y la cifra restante en Expediente coincidieron. SQL confirmó cinco resoluciones y un movimiento de lista por programa. Es una prueba de integración, sin valor de constancia normativa ni contable.

### Cierre del recorrido de demostración

El rol `administracion_finanzas` abrió los cinco formularios desde el enlace de cada fila. `recorrido_aislado.py --expedientes CC PSA RHF PS MFS --completar` registró adhesión, formalización, compromisos, órdenes, entregas, confirmaciones, formatos de seguimiento, pase e indicador UIPPE. Se usó la API en todos los pasos. Los importes son casos de prueba y no representan una validación de montos oficiales.

| Programa | Lista | Órdenes avisadas | Entregas confirmadas | Padrón | Archivos de cierre |
|---|---:|---|---:|---:|---:|
| CC | 6000 | 6000 | 6000 | 6000 | 3 |
| PSA | 70000 | 49000 + 21000 por Fiduciaria | 70000 | 70000 | 3 |
| RHF | 56000 | 39200 + 16800 | 56000 | 56000 | 3 |
| PS | 40000 | 28000 + 12000 | 40000 | 40000 | 3 |
| MFS | 30000 | 21000 + 9000 | 30000 | 30000 | 3 |

Se contrastaron por SQL las agrupaciones por solicitud de `pedido_pago`, `entrega_aviso` y `documento_solicitud` con la resolución vigente y un movimiento de lista por programa. Las cinco solicitudes estaban cerradas y las nueve entregas confirmadas. Se ejecutó de nuevo `infra/e2e_demo.cjs` sin modificaciones. Las 39 comprobaciones pasaron con esta precarga alternativa. Los tres fallos anteriores con la base sin solicitudes y el 422 de `seed_demo.py` permanecen en el registro.

El caso de catálogo anónimo `test_catalogo_anonimo_no_es_una_lista_de_convocatorias` falló con 500 antes de F07. Tras distinguir el catálogo volvieron a pasar las 23 pruebas del proxy, incluido el caso de cuenta inactiva.

### Vigencia y transporte

- Convocatorias pasó 27 casos. Se trasladaron los límites de fechas originales sin modificar sus expectativas y se incluyó un borrador. La consulta sin fecha conserva el JSON interno anterior.
- Orquestador pasó 23 pruebas tras mover la fecha y 30 tras añadir cobertura de errores, archivos, confianza de la identidad y trazas. Las pruebas del proxy usan respuestas HTTP controladas. La responsabilidad por el cálculo de vigencia se prueba en el servicio real.
- Expediente Digital pasó 202 pruebas con trazas. En la nueva prueba `test_traza_unica_de_la_consulta_a_los_proveedores` los tres envíos conservan el identificador y descartan una cabecera mal formada.

## ARQ-01 a ARQ-04 · corte de continuación

Ejecutado con `uv run --directory services/<servicio> pytest -q -p no:cacheprovider` sobre el árbol reorganizado.

| Servicio | Antes | Después | Diferencia |
|---|---:|---:|---|
| convocatorias | 27 | 28 | +1 prueba arquitectónica |
| dictaminacion | 54 | 55 | +1 prueba arquitectónica |
| expediente-digital | 212 | 213 | +1 prueba arquitectónica |
| formalizacion-seguimiento | 40 | 41 | +1 prueba arquitectónica |
| metricas-cierre | 13 | 14 | +1 prueba arquitectónica |
| orquestador | 31 | 31 | Sin cambios; fuera del alcance de reestructuración |
| auditoría | 5 | 5 | Inventario regenerado; mismas comprobaciones |

No hubo pruebas fallidas ni regresiones en los cinco servicios. La prueba arquitectónica comprueba capas, pureza del dominio, dependencias entre capas, ciclos, registros de programa y fronteras entre servicios. Su capacidad de detección se verificó en una copia temporal con imports prohibidos inyectados.

La prueba de humo de la auditoría (`test_smoke.py`) sigue dependiendo de un frontend y un navegador en ejecución; no forma parte del recuento aprobado de la línea base y su fallo en este entorno no es una regresión del código.

### Compatibilidad de contratos

Se generó `app.openapi()` para cada servicio en `08ae3c4` y en el árbol reorganizado, con `PYTHONHASHSEED=0`, y se comparó el JSON ordenado. Resultado idéntico en convocatorias, dictaminacion, expediente-digital, formalizacion-seguimiento y metricas-cierre. Los `negocio.py` históricos no montados no forman parte de ese contrato.

## Consolidación final ARQ-01 y ARQ-03

| Servicio | Línea base | Aprobadas | Fallidas |
|---|---:|---:|---:|
| convocatorias | 28 | 28 | 0 |
| dictaminacion | 55 | 55 | 0 |
| expediente-digital | 213 | 213 | 0 |
| formalizacion-seguimiento | 41 | 41 | 0 |
| metricas-cierre | 14 | 14 | 0 |
| orquestador | 31 | 31 | 0 |
| auditoría arquitectónica | 5 | 5 | 0 |
| **Total** | **387** | **387** | **0** |

Comprobaciones adicionales:

- Importación de todos los módulos de los cinco servicios: 0 errores.
- OpenAPI con `PYTHONHASHSEED=0`: idéntico en los cinco servicios.
- Alembic `heads`: convocatorias `20261212_0009`, dictaminación `20261102_0002`, expediente `20261216_0038`, formalización `20261102_0002`, métricas `20261102_0002`, orquestador `20261206_0004`. Coinciden con los heads documentados.
- `docker compose config`: válido en el Compose principal y en el de demostración.
- Construcción de imágenes `convocatorias` y `expediente-digital`: completada.
- Integración entre servicios: las pruebas de Expediente levantan Dictaminación, Formalización y Métricas como procesos ASGI independientes.
- Frontend y E2E: no ejecutados en esta continuación porque no hay un entorno aislado levantado; no se contabilizan como aprobados.
- La prueba de humo de auditoría sigue requiriendo frontend y navegador; no forma parte del recuento aprobado.

## Revisión EXT · Resultados

| Bloque | Resultado | Alcance |
|---|---|---|
| Pruebas arquitectónicas reforzadas | 2 por servicio en los cinco | Capas, pureza, imports relativos, ciclos, registros, coordinación en routers, motores y detección negativa |
| Pruebas negativas | 6 violaciones controladas detectadas en cada servicio | Se inyectan en una copia temporal: dominio a infraestructura, import relativo, registro incompleto, ciclo, escritura en router, motor duplicado |
| Servicios | 382 aprobadas, 0 fallidas | Seis servicios |
| Auditoría arquitectónica | 5 aprobadas | Inventario reproducible |
| Frontend | 4 ejecutores aprobados y compilación correcta | `npm test` y `npm run build` |
| Visor Forestal | 74 aprobadas, 5 fallidas | Las fallas dependen de datos externos (503); no se tocó el Visor |
| OpenAPI | Idéntico en los cinco servicios | `PYTHONHASHSEED=0` |
| Alembic | Heads correctos en los seis servicios | Sin conexión a base de datos |
| Docker | Configuración válida y dos imágenes construidas | `convocatorias` y `expediente-digital` |
| Integración entre servicios | Aprobada en Expediente | Procesos ASGI independientes de Dictaminación, Formalización y Métricas |
| E2E y cuentas múltiples | No ejecutadas | Sin entorno aislado levantado |

## ARQ-05 a ARQ-15 · corte implementado

| Servicio | Línea base | Aprobadas | Fallidas |
|---|---:|---:|---:|
| Convocatorias | 29 | 30 | 0 |
| Dictaminación | 56 | 56 | 0 |
| Expediente Digital | 214 | 227 | 0 |
| Formalización y Seguimiento | 42 | 42 | 0 |
| Métricas y Cierre | 15 | 15 | 0 |
| Orquestador | 31 | 31 | 0 |
| Auditoría arquitectónica | 5 | 5 | 0 |
| **Total del trámite** | **392** | **406** | **0** |

- Las seis pruebas nuevas de Expediente son de edad mínima y las dos de shapefile son de persistencia y rechazo explícito de múltiples anillos.
- La prueba nueva de Convocatorias comprueba que la misma publicación repetida no crea otro anexo ni historial.
- Frontend: cuatro ejecutores aprobados y compilación correcta tras los cambios de BUG-001 y BUG-003.
- No ejecutadas: E2E en entorno aislado, pruebas multisesión y validación remota del workflow de CI.

## ARQ-10 · Recuperación de publicación

| Servicio | Aprobadas | Nuevas |
|---|---:|---:|
| Expediente Digital | 228 | 1 (operación repetida sin duplicar actos, libro ni archivos) |
| Orquestador | 36 | 5 (fallo previo, fallo intermedio, respuesta perdida, concurrencia, reinicio) |
| Convocatorias | 30 | 0 (se amplió la prueba de deduplicación por operación) |

Total de servicios: 407. Con la auditoría arquitectónica: 412. Todas aprobadas.
