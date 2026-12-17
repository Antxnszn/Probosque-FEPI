# Estado de la refactorización del trámite

## Punto de partida

El 16 de diciembre de 2026 se verificó `test/tramite-auditoria-integral` en `67201f389a8bb998b452331f858f72a356897d0a`. Coincide con `develop` y la referencia local de `origin/develop`. Sin cambios de código propios al iniciar.

- El índice ya contenía 51 bajas de `scripts/` (8146 líneas). SHA-256 de `git diff --cached --binary` igual a `6aa18f17d1c349682112a24fbf3dc8d509f2a0d7ca59a316398cff2390c62643`.
- `auditoria/` ya existía fuera del índice. Se preservan sus informes, inventario, pruebas, framework y resultados. El nuevo trabajo documental se limita a este subdirectorio.
- El Compose principal está detenido. Las pruebas usan el proyecto propio `fepi-ref-67201f3-fgdm2ste` del Compose de demo, con código montado en lectura, red, almacenamiento y PostgreSQL exclusivos. El puerto del frontend se limita a 127.0.0.1 en 18973.

## Bitácora

### Fase 1 en curso · corte previo al código

- Revisados AGENTS, servicios, routers, modelos, Compose, contratos, proxy, frontend y pruebas. Se capturaron los seis OpenAPI efectivos con semilla hash fija y se verificaron los heads en las seis bases de ensayo.
- Línea base local de 167 pruebas de servicios y 5 comprobaciones de auditoría aprobadas. Pasaron los cuatro ejecutores del frontend. La compilación ya tiene 11 errores TypeScript. El seed falló al repetir la convocatoria CC después de almacenar cinco anexos. Playwright en ejecución.
- Decisión de aislamiento. Se excluyen los scripts ya retirados del árbol de trabajo, los routers históricos y los datos principales. Ningún cambio a tablas ni normas.
- Archivos propios hasta aquí. Este registro y las matrices de auditoría en preparación. Los entornos, trazas y copias de comparación son temporales.
- Siguiente tarea. Completar la clasificación por operación y la correspondencia de consumidores, documentar las fronteras transaccionales y preservar los resultados del navegador antes de extraer reglas.

### Cierre de la auditoría inicial y entrada en fase 2

- 782 funciones y clases de módulo, 269 métodos montados en los seis procesos y 33 declaraciones históricas sin montar. Se identificaron 125 métodos bajo el prefijo público, de los que cinco cubren el comodín. Hay un GET de salud adicional. Matrices 03, 04 y 07 generadas desde el corte y perfilado de las pruebas.
- Playwright en la red aislada pasó 36 de 39 casos. Las tres esperas agotadas se registran en 09. SQL confirmó un anexo por programa. No se reprodujo el 422 de anexos.
- Pendiente separar las decisiones que pueden viajar por contrato de las escrituras atómicas en Solicitud, documentos, resolución y movimientos. La siguiente tarea es fijar las titularidades, el contrato de la extracción y el orden reversible en 02, 05, 06 y 08.

### Fase 2 y entrada en fase 3

- Se creó `epic/refactorizacion-dominios-programas` desde el mismo develop conforme a AGENTS. Huella del índice conservada. Los doce archivos de seguimiento están en este directorio.
- Decisiones de titularidad y fronteras en 02 y 06, reglas de origen en 05, corte reversible en 08 y riesgos en 10–11. La migración de datos enlazados queda condicionada. Ninguna escritura paralela.
- Siguiente tarea. Extraer reglas generales de Convocatorias, solicitud y presupuesto con pruebas unitarias, después convertir las ramas de programa en políticas verificables.

### Fase 3 · Convocatorias

Se extrajeron contratos de entrada, publicación, anexo, versiones y catálogo en `services/convocatorias/app/{contratos.py,general,programas}`. Se sustituyeron ramas y validaciones en `negocio.py`, `modelos.py` y `main.py`. Pasaron 12 casos originales y 10 de `tests/test_publicacion.py`. No había tarifas distintas en este servicio. Sigue el libro presupuestal y la caracterización de expediente por programa.

### Fase 3 · Libro y postulación

Siete pruebas de caracterización pasaron antes y después de extraer el libro. Se separaron cálculo en `app/general/presupuesto.py`, partidas en `app/programas/presupuesto.py` y escritura en `app/persistencia/presupuesto.py`. Comité, pagos y reintegros usan esa única puerta. El depósito bloquea la solicitud y el libro serializa comandos por partida en PostgreSQL. Validación concurrente pendiente.

Se separaron contratos, catálogos, identidades, representación, envío y carga ORM de la solicitud. Se ajustaron los consumidores en archivos, cierre, comité, pedidos, entregas, formalización y seguimiento. Pasaron 138 pruebas de Expediente y 22 de Convocatorias. Se capturaron 1500 entradas deterministas frente al commit inicial para comparar la siguiente extracción.

### Comprobación de fase 3 y entrada en fase 4

Los seis esquemas efectivos se exportaron de nuevo. Convocatorias y Expediente mantuvieron la misma estructura que la base. Las 1500 comparaciones deterministas coincidieron, huella `4c3d43c150baa3a367ad0e6b156c63a7b9ad5dcc4e1efecfa05c26446c8f6659`. Sigue la selección de políticas de solicitud, medición y documentos.

### Fase 4 · Postulación

Se conectaron las cinco políticas en `expediente-digital/app/programas/*/postulacion.py`. Requisitos, superficies, convenio, formato 501 y envío eligen la regla por programa. Una omisión de `tecnicos` al construir las políticas impidió inicialmente cargar las pruebas. Corregida antes de avanzar, las 138 pruebas pasaron y las 1500 salidas coincidieron con la base. Sigue separar la medición antes de trasladar los indicadores.

### Fase 4 · Medición y geometría

Se separaron `general/geometria.py`, `general/visita.py` y las cinco políticas de visita. Se adaptaron archivos, solicitudes, cierre, seguimiento y el import histórico. Pasaron 155 pruebas de Expediente y las 1500 comparaciones, incluidos los nuevos límites por modalidad. La prueba con minuta valida contenido persistido, ausencia de escrituras al rechazar y rol de Delegación. F01 queda separado en 10. Sigue conectar las evidencias de periodo y eliminar el ciclo de reintegros.

### Fase 4 · Documentos de periodo

Se conectaron `general/periodo.py`, `programas/*/periodo.py`, `general/reintegro.py` y la consulta de hectáreas. Se sustituyeron las llamadas de solicitudes, formalización, pedidos, entregas, seguimiento, cierre y reintegro. Un import faltante de `CIERRE_ARCHIVOS` originó 40 fallos transitorios. Corregido el import, pasaron las 155 pruebas y la comparación de 1500 salidas. Se añadieron pruebas de evidencia, incumplimiento, programa y puesto de pago. La revisión estática de dependencias Python no encontró ciclos en las seis aplicaciones.

### Entrada en fase 5 por bloques

Se continúa la extracción general y por programa de cada responsabilidad en su propietario antes del cambio de consumidor. La unidad siguiente es la lectura UIPPE. Primero se prueban la agregación y la elegibilidad en Métricas. Después se conecta Expediente por HTTP y se vuelve a comparar el resultado, incluidas las lecturas sin datos.

### Fase 5 · Proveedor de métricas

Antes del traslado pasaron 169 pruebas de Expediente y coincidieron seis OpenAPI y seis inventarios de modelos. Se congelaron 101 consultas de padrón de tamaño creciente. Se montaron solo `/interno/v1/indicadores` y `/interno/v1/cierres` en `metricas-cierre/app/evaluacion.py`, respaldados por `general`, `programas` y `contratos.py`. Pasaron las 13 pruebas del proveedor. Se configuraron orígenes, transporte y arnés de procesos ASGI en Expediente e infraestructura. Sigue sustituir las llamadas originales y cotejar padrones, permisos y cierres.

### Fase 5 · Consumidor de métricas

Se conectó `expediente-digital/app/cierre.py` mediante `integraciones/metricas.py`. La prueba original de cierre pasó con el proveedor ASGI real y coincidieron todos los padrones, conteos e indicadores de 101 consultas. Se comprobó la ausencia de otras referencias y se retiró `metricas_visita.py` de Expediente después de la comparación. La asociación con nombres y folios sigue siendo local. La bandeja evalúa una vez por lote y el pase bloquea la solicitud. Sigue la caracterización financiera en Formalización.

### Fase 5 · Formalización y Seguimiento

Corte posterior de Métricas con 181 pruebas de Expediente y 13 de Métricas aprobadas. Antes de trasladar los pagos se congelaron 1500 casos de `pago_de`, renglones de pedido, plazo, hechos y segunda ministración. En `formalizacion-seguimiento/app` se implementaron `general/{adhesion,ministraciones,seguimiento}.py`, `programas/*/{adhesion,ministraciones}.py` y el proveedor `evaluacion.py` sin activar `negocio.py`. Continúa validación aislada y sustitución por lote.

### Fase 5 · Consumidor de Formalización

Pasaron 26 pruebas del proveedor y 181 de Expediente tras sustituir los cálculos. Coincidieron las 1500 salidas de pago, pedido, adhesión y segunda orden. Se actualizaron `integraciones/formalizacion.py` y los adaptadores de formalización, pedidos, entregas, seguimiento, reintegro y cierre. El cálculo previo al comprobante y a cada cambio de pedido se reutiliza durante la transacción. Sigue la extracción jurídica, técnica y del Comité en Dictaminación.

### Fase 5 · Proveedor de Dictaminación

Se capturaron 16 pares de resultados, 60 acuses o rechazos y 250 respuestas y persistencias técnicas en el original. Se implementaron `general/{dictamen,comite,listas}.py`, los cinco pares de políticas, `contratos.py` y `evaluacion.py` en Dictaminación. Quórum, puntuación, conceptos, elegibilidad, audiencia, cambios de lugar y actuación previa se prueban antes de cambiar el consumidor. La siguiente tarea es enlazar las consultas y la publicación transaccional.

### Fase 5 · Consumidor de Dictaminación

Pasaron 21 pruebas del propietario y 181 de Expediente con procesos ASGI independientes. `integraciones/dictaminacion.py` alimenta solicitudes, comité y la estadística de adhesión. Se separaron DTO en `contratos/comite.py` y `contratos/dictaminacion.py`. Coincidieron las 326 comparaciones. Continúa la comprobación transaccional de publicación antes de abordar los cálculos exclusivos de la interfaz.

### Publicación y entrada en fase 6 de compatibilidad

Pasaron 13 pruebas de publicación y presupuesto en conjunto. El primer intento de prueba positiva tenía tope cero y pedía una hectárea. Se conservó el rechazo y se ajustó el dato de la prueba positiva a una hectárea factible. Se comprobó que las cinco claves conservan historial y no aplican doble cargo. Un rechazo antes de la escritura, un fallo al registrar el movimiento y una caída del proveedor dejan intactos el libro, las resoluciones y los archivos. Las seis estructuras de persistencia no cambiaron. Coincidencia completa de OpenAPI en Expediente, Convocatorias y Orquestador. Los otros tres servicios añaden métodos internos.

El bloque siguiente resuelve los once errores de compilación previos sin cambiar la configuración TypeScript. Después se extraerán la priorización y el cálculo previo a la publicación que solo se ejecutaban en `ListasVista.tsx`.

### Reanudación de la fase 6

El árbol al reanudar ya contiene los commits `9e0809a`, `b90669f`, `3bae41c` y `c86b94f`. HEAD y su referencia local de seguimiento apuntan a `c86b94f58a0f49609d51a5e53c83305d5f31d173`. Se conserva ese trabajo. La huella de las 51 bajas preexistentes en el índice y los hashes de los archivos originales de auditoría coinciden con el punto de partida. Los nuevos cambios se realizan en la misma rama y sin publicar.

El build TypeScript y Vite terminó correctamente tras las correcciones locales y pasaron los cuatro ejecutores del frontend. Se confirmó que la base aislada de Expediente seguía sin solicitudes ni movimientos antes de repetir las pruebas de navegador. Se recargaron únicamente los seis servicios de esa red. Sigue la comparación de la propuesta de listas y la retirada de los cálculos duplicados del navegador.

### Caracterización de listas antes del traslado

La repetición de Playwright en la red de demostración aislada devolvió 36 de 39 y las tres incidencias de la base. En un directorio temporal se transpilaron las funciones originales de `ListasVista.tsx` y `medicionInicial` de `parametrosVisita.tsx` para conservar 101 lotes de hasta cien filas antes del cambio. La siguiente unidad extrae las cotizaciones por programa en Formalización, valida pagos y después traslada orden, corte y motivos a Dictaminación. Continúa la fase 6 para verificar la compatibilidad del consumidor.

### Propuesta de listas · Cotización

Se añadió `POST /interno/v1/cotizaciones` en Formalización y se compartieron las cuotas y la selección de conceptos con el plan de pago. Pasaron 40 pruebas incluidas 14 de cotización y se repitió la equivalencia de los 1500 pagos con `67201f3`. Archivos del bloque en `formalizacion-seguimiento/app/general/{cotizaciones,ministraciones}.py`, `programas/*/ministraciones.py`, `contratos.py`, `evaluacion.py` y `tests/test_cotizaciones.py`. Sigue el orden y el corte por partida en Dictaminación.

### Propuesta de listas · Dictaminación

Pasaron 37 pruebas de Dictaminación. Coincidieron los 326 resultados anteriores al compartir los datos de quórum y asientos. Se agregaron `general/{priorizacion,propuestas}.py`, `programas/*/priorizacion.py`, el registro explícito, la salida de `contratos.py` y el método protegido `POST /interno/v1/propuestas` en `evaluacion.py`. Se conserva el vector de MFS con o sin puntaje y el desempate por día específico de RHF. Continúa el adaptador de lectura del expediente y del libro.

### Propuesta de listas · Lectura y control de acceso

Se incorporó la lectura específica en los módulos de persistencia de Expediente, el adaptador `integraciones/propuestas.py`, la proyección `Visita.para_lista` de cada política y el GET `/listas/propuesta` en Expediente y Orquestador. Se reutiliza `_consolidar` para los saldos. Pasaron los 13 casos anteriores del libro y de publicación, 187 pruebas de Expediente y 18 del proxy antes de agregar las nuevas pruebas, 20 de informe en la segunda iteración y 14 y 4 nuevas del adaptador y del proxy respectivamente. En dos recorridos independientes coincidieron las 505 propuestas de 101 lotes con 5050 filas frente a las funciones de React en `67201f3`. Queda sustituir al consumidor sin modificar el envío de publicación, eliminar el cálculo de React y probarlo con datos en el proyecto de demostración aislado.

### Propuesta de listas · Consumidor web

Se retiraron las copias de catálogos, asientos, orden y cuotas en `ListasVista.tsx`. `propuestas.ts` transforma el resultado al cuerpo histórico de publicación. `usePropuestas.ts` selecciona convocatoria, descarta respuestas obsoletas y serializa ediciones. Se añadió `scripts/run-propuestas-tests.mjs` al comando de prueba del frontend. Compilaron TypeScript y Vite. Tras separar las inicializaciones de estado por programa, Oxlint no produjo avisos en los tres archivos de la vista. El adaptador de envío real coincidió en las 505 propuestas. Sigue la validación en el proyecto Compose de ensayo.

### Red aislada · De recepción a publicación

Los cinco ejecutores de frontend pasaron. El Playwright de demo repitió los tres fallos sin precarga. Con la base propia vacía de solicitudes y movimientos se incorporaron `infra/pruebas/{recorrido_aislado.py,listas_aisladas.cjs}`. Se verificaron 201 y 409 concurrentes en la misma partida, con una sola escritura, autorización, lectura triple de saldos y cinco solicitudes completas hasta ambos dictámenes. Playwright guardó dos ajustes rápidos y se verificó el saldo, composición del Comité, actas, publicación por convocatoria y los cinco movimientos posteriores. Dos intentos del lector de PDF se detallan en 09. Sigue ensayar el paso a formalización, pedidos, seguimiento y pase al archivo.

### Red aislada · De formalización a cierre y siguiente bloque

Quedaron cinco casos cerrados tras `--expedientes CC PSA RHF PS MFS --completar`. Se pudieron abrir los cinco contratos con el rol de Finanzas. La segunda ejecución de Playwright con los datos de prueba tramitados pasó los 39 casos. Se documentan en 09 los importes cotejados y en 10 los límites de los hallazgos. La huella del índice sigue intacta.

En el recorrido de compatibilidad se reprodujo el 500 previo de `GET /api/tramite/v1/programas`. El Orquestador aplica la lectura de vigencia sobre elementos sin fechas. Se continúa con la extracción de vigencia en Convocatorias y con la consolidación de transporte, conservando autorización, archivos y fecha operativa del proxy. Se comprobaron referencias en el árbol antes de recuperar el nombre `app/reenvio.py` para el transporte común. La versión anterior de ese archivo carece de importadores.

### Catálogo y transferencia de vigencia

Se reprodujo H10 con `test_catalogo.py`, que devolvía 500 antes de separar el tratamiento de las filas del catálogo. Tras la corrección pasaron 23 pruebas del Orquestador. El siguiente corte conserva la fecha de operación definida por la plataforma y mueve el cálculo de la lectura al propietario de las convocatorias.

### Transporte de solicitudes y convocatorias

Las 27 pruebas de Convocatorias cubren los cuatro límites de fecha trasladados desde el proxy, el borrador y la omisión de la cabecera opcional. En el Orquestador se concentraron la fecha de operación en `app/config.py`, el directorio de nombres en `app/identidades.py` y HTTP en `app/reenvio.py`. La fecha entregada a Convocatorias procede de configuración o reloj. El proxy lee la decisión y mantiene los permisos. Se inicia la verificación del identificador de petición a través de los proveedores.

### Trazabilidad y entrada en la extracción de parámetros

Pasaron 30 pruebas del Orquestador y 202 de Expediente Digital. Se verificó `X-Request-ID` en una creación y en las tres llamadas de una propuesta, incluidos identificadores no confiables. Se preservan contenido y nombre de PDF, rechazos y cabeceras de identidad. El transporte anterior de `reenvio.py` se sustituyó tras constatar su falta de importadores.

La consulta de parámetros todavía se calcula en `parametrosVisita.tsx`. Se toma una muestra de las cinco variantes, incluidos gabinete MFS, segmentos antiguos, reglas de cuenca y supervivencia. La siguiente extracción pasará a Dictaminación las comparaciones informativas, sin sustituir el dictamen firmado ni dar al cliente control sobre programa, tipo de solicitante, declaración o certificación.

### Parámetros de CC y RHF

Se congelaron las salidas de 2500 evaluaciones del frontend del commit inicial (22 046 filas). El primer corte cotejó 1000 casos de CC y RHF, con 9498 filas idénticas. Las 37 pruebas previas de Dictaminación pasaron tras compartir conversiones numéricas con la priorización. Continúan PSA, MFS y PS y después los contratos de consulta.

### Parámetros de los cinco programas
Los 2500 casos del código de partida coinciden con las políticas especializadas en `dictaminacion/app/programas/*/parametros.py`, incluidas las 22 046 filas. Pasaron de nuevo las 37 pruebas previas del servicio. Se incorporan casos directos de límites, exclusiones, selección y control de llamada interna. Siguiente bloque, proyección desde la solicitud y prueba comparativa por HTTP.

### Proyección de parámetros y contrato interno

Las 54 pruebas de Dictaminación pasaron. El segundo cotejo con `Visita.para_parametros`, cliente de Expediente Digital y proveedor ASGI en otro proceso repitió las 22 046 filas sin diferencias. Solo se consultan los campos de visibilidad, tipo, certificación y declaración aplicable. Sigue verificar el aislamiento por cuenta y delegación y sustituir los cinco puntos de renderizado en React.

### Integración de la vista previa

Las pruebas nuevas del expediente (10) y del proxy (1) pasaron. Se mantiene la visibilidad de la consulta de solicitud, incluida la propia. Se sustituyeron las cinco llamadas en `Solicitudes.tsx` por `TablaParametros.tsx` y se retiraron los evaluadores en `parametrosVisita.tsx` tras revisar importadores. La petición de medición excluye inventario y dibujos. Se protege la vista frente a respuestas obsoletas y fallos de contrato. Siguen la compilación, los ejecutores de frontend y la comparación de los servicios.

### Continuación ARQ-01 a ARQ-04 · corte de partida

Se retomó la rama `epic/refactorizacion-dominios-programas` en `08ae3c4`, sin trabajo posterior en el remoto. Las 51 bajas de `scripts/` siguen en el índice y no se tocaron. Línea base antes de esta continuación: Convocatorias 27, Dictaminación 54, Expediente Digital 212, Formalización y Seguimiento 40, Métricas y Cierre 13, Orquestador 31 y auditoría 5 pruebas aprobadas. Total de servicios, 377.

### ARQ-01 y ARQ-02 · Convocatorias

- `config.py`, `db.py`, `modelos.py` y `archivos.py` pasaron a `app/infraestructura/{configuracion,base_datos,modelos,archivos}.py`.
- `actor.py` pasó a `app/api/dependencias.py` y los cuerpos Pydantic a `app/api/contratos.py`.
- El router activo de `negocio.py` se dividió en `app/api/rutas/convocatorias.py` (adaptadores HTTP), `app/api/presentacion.py` (serialización), `app/aplicacion/convocatorias.py` (casos de uso) y `app/infraestructura/repositorio.py` (consultas y escrituras).
- `visible`/`administra` se separaron en `app/general/acceso.py`; las transiciones de estado en `app/general/estado.py`; los errores de dominio en `app/general/errores.py` y su traducción HTTP en `app/api/errores.py`.
- `main.py` quedó como composición y las rutas de sistema pasaron a `app/api/rutas/sistema.py`.
- Resultado: 28 pruebas aprobadas (27 previas y la nueva arquitectónica) y OpenAPI idéntico al corte.

### ARQ-01 y ARQ-02 · Dictaminación

- `config.py`, `db.py` y `modelos.py` pasaron a `app/infraestructura/`; `actor.py` a `app/api/dependencias.py`; `contratos.py` a `app/api/contratos.py`; `evaluacion.py` a `app/api/rutas/evaluacion.py`.
- `decidir` se trasladó a `app/api/errores.py`. La comprobación de sesión por programa pasó a `app/programas/comite.py` como `sesion_de`, conservando el mensaje 422.
- Las rutas de sistema pasaron a `app/api/rutas/sistema.py`. `negocio.py` no montado se conserva como histórico con sus imports actualizados.
- Resultado: 55 pruebas aprobadas (54 previas y la nueva arquitectónica) y OpenAPI idéntico.

### ARQ-01 y ARQ-02 · Formalización y Seguimiento

- Mismo traslado de configuración, base de datos, modelos, dependencias, contratos y router de evaluación a las capas nuevas.
- Rutas de sistema en `app/api/rutas/sistema.py`. `negocio.py` histórico conservado sin montar.
- Resultado: 41 pruebas aprobadas (40 previas y la nueva arquitectónica) y OpenAPI idéntico.

### ARQ-01 y ARQ-02 · Métricas y Cierre

- Mismo traslado de configuración, base de datos, modelos, dependencias, contratos y router de evaluación a las capas nuevas.
- Rutas de sistema en `app/api/rutas/sistema.py`. `negocio.py` histórico conservado sin montar.
- Resultado: 14 pruebas aprobadas (13 previas y la nueva arquitectónica) y OpenAPI idéntico.

### ARQ-01 a ARQ-04 · Expediente Digital

- Infraestructura: `configuracion`, `base_datos`, `modelos`, `geometria`, `mapa_predio`, `clientes/` (antes `integraciones/`), `persistencia/` (antes en la raíz), `documentos/` (acuse, formatos y plantillas oficiales) y las plantillas DOCX.
- API: `actor.py` a `api/dependencias.py`; los nueve routers a `api/rutas/`; las rutas de sistema a `api/rutas/sistema.py`; los manejadores de errores a `api/errores.py`; `main.py` quedó como composición.
- Reglas generales extraídas de los routers: `general/acceso.py` (visibilidad y edición), `general/acceso_documentos.py` (descarga por puesto y etapa), `general/requisitos_documentales.py`, `general/informe_visita.py` y `general/superficie_solicitud.py`.
- Aplicación: `aplicacion/revision.py` conserva el flujo de revisión documental y ahora lanza errores de dominio; la normalización de nombres y documentos pasó a `infraestructura/persistencia/nombres.py`.
- El paquete `contratos/` se conserva en la raíz como contrato de frontera compartido por la API y los clientes HTTP internos. Está justificado en 02.
- Resultado: 213 pruebas aprobadas (212 previas y la nueva arquitectónica) y OpenAPI idéntico.

### ARQ-04 · Pruebas arquitectónicas

Se agregó `infra/pruebas/arquitectura.py`, compartido por los cinco servicios, y un `tests/test_arquitectura.py` en cada uno. Comprueba capas obligatorias, pureza del dominio, dependencias permitidas entre capas, ausencia de ciclos de importación, registros completos de los cinco programas y ausencia de fronteras entre servicios. Se verificó que detecta violaciones introducidas en una copia temporal.

### Estado de las actividades

| ID | Estado | Evidencia o pendiente |
|---|---|---|
| ARQ-01 | Completo en los cinco servicios | Routers en `api/rutas/` sin reglas de negocio; dependencias de identidad en `api/dependencias.py`; contratos y proyecciones en `api/`; casos de uso en `aplicacion/`; persistencia y clientes en `infraestructura/`. |
| ARQ-02 | Completo en los cinco servicios | Configuración, base de datos, modelos, clientes, archivos, documentos y repositorios bajo `infraestructura/`. |
| ARQ-03 | Completo para el código activo | Reglas generales en `general/`, particulares en `programas/`; los cuatro `negocio.py` no montados quedan clasificados como históricos para ARQ-11. |
| ARQ-04 | Completo en los cinco servicios | Estructura homogénea y pruebas arquitectónicas reforzadas (capas, pureza, ciclos, montaje de routers, registros de programa). |

Siguiente tarea: ARQ-05. No se modificaron reglas, montos, contratos públicos, migraciones ni datos.

### Consolidación ARQ-01 y ARQ-03 · Expediente Digital

Se extrajeron a `app/aplicacion/` los casos de uso de los nueve routers activos: solicitudes, formalización, seguimiento, entregas, pedidos, comité, cierre, reintegro y presupuesto. Los routers quedaron con funciones de endpoint, dependencias de identidad y proyecciones de respuesta. Para evitar que la capa de aplicación dependiera de la API se separaron:

- `api/presentacion.py`: serialización del agregado y sus piezas.
- `api/dependencias.py`: identidad, autorización y comprobaciones de estado HTTP.
- `general/`: acceso, adhesión, cierre documental, resumen, banco, documentos y reglas de programa existentes.
- `infraestructura/`: persistencia, clientes internos, archivos, plantillas y generación documental.

Tamaño de `api/rutas/solicitudes.py`: 1561 líneas al iniciar esta continuación y 304 al cerrar, todas de endpoints. La aplicación equivalente está en `aplicacion/solicitudes.py`. La reducción no se usó como criterio: se revisó que cada endpoint conserve ruta, método, parámetros, permisos y respuesta.

### ARQ-03 · Clasificación final del código activo

| Responsabilidad | Ubicación | Programa |
|---|---|---|
| Postulación, requisitos, superficie, geometría, visita, periodo | `general/` + selección en `programas/` | General y particular |
| Catálogo de convocatorias | `convocatorias/app/programas/__init__.py` | Los cinco, explícito |
| Adhesión, banco, acceso documental | `expediente-digital/app/general/` | General |
| Dictamen, comité, listas, parámetros, priorización, propuestas | `dictaminacion/app/general/` y `programas/*/` | General y particular |
| Ministraciones, adhesión, seguimiento, cotizaciones | `formalizacion-seguimiento/app/general/` y `programas/*/` | General y particular |
| Indicadores y cierre | `metricas-cierre/app/general/` y `programas/*/indicadores.py` | General y particular |
| Revisión documental y coordinación de casos | `aplicacion/` | General, sin ramas por programa |
| Persistencia, clientes HTTP, archivos, PDF | `infraestructura/` | No aplica |

Ninguna regla particular activa quedó fuera de `programas/`. Los cuatro `negocio.py` sin montar de Dictaminación, Formalización, Métricas y Expediente permanecen como código histórico importable y sin consumidores, pendientes de ARQ-11.

### Revisión EXT-01 a EXT-10

- **EXT-01.** No hay diferencias acreditadas entre programas en Convocatorias; no se crearon carpetas. `uq_programa_una_convocatoria` quedó clasificada como restricción técnica heredada: la base la retiró en la migración 0009 para admitir historia, pero el ORM y la aplicación la conservan. No se eliminó; falta la decisión por ejercicio.
- **EXT-02.** La prueba arquitectónica ahora prohíbe inferir el ejercicio con `.year` sobre el reloj. Persisten sin columna de ejercicio las bolsas, movimientos, resoluciones y pagos; requiere migración y decisión (ARQ-09).
- **EXT-03.** `infra/pruebas/arquitectura.py` detecta imports relativos, dominio hacia infraestructura, registros por comprensión, ciclos, escrituras de sesión en routers, motores duplicados y clientes internos en routers. Se agregaron pruebas negativas que inyectan seis violaciones y comprueban su detección.
- **EXT-04.** No se migró ningún agregado. La matriz de propietarios y el checklist de ocho pasos están en `08_PLAN_MIGRACION.md`.
- **EXT-05.** Los tokens internos se comparan con `hmac.compare_digest`. La identidad la construye el Orquestador desde la cuenta autenticada. Riesgo abierto: puertos de servicio publicados en el host y token interno compartido.
- **EXT-06.** El Visor activo es `modules/probosque/backend`; `platform-api` es el esqueleto anterior. No se modificó el Visor, Nginx ni sus dependencias. Sus pruebas dieron 74 aprobadas y 5 fallidas por datos externos.
- **EXT-07.** H01–H07 quedaron clasificados en `10_RIESGOS_Y_DECISIONES.md`. H03 está confirmado en código: el cierre calcula sin marcas de publicación y los pedidos con ellas. No se cambiaron importes.
- **EXT-08.** La trazabilidad `X-Request-ID` está verificada. La publicación de listas sigue siendo una escritura en dos servicios sin idempotencia ni reanudación; queda para ARQ-10.
- **EXT-09.** OpenAPI idéntico, pruebas y compilación del frontend aprobadas. La verificación con cuentas y sesiones distintas no se ejecutó.
- **EXT-10.** No hay workflows de GitHub Actions. Los comandos verificados quedan documentados para cuando exista ejecutor.

No se iniciaron ARQ-05 a ARQ-15.

### Continuación ARQ-05 a ARQ-15 · primer corte implementado

Se conservó la rama y los 51 cambios preexistentes de `scripts/`. No se hizo push ni merge. El estado por actividad es el siguiente, sin marcar como completo lo que no tiene implementación funcional verificada:

| ID | Estado | Evidencia | Bloqueo o pendiente |
|---|---|---|---|
| ARQ-05 | BLOQUEADO | El Orquestador enruta a los propietarios actuales; no hay propietario nuevo preparado | Depende de ARQ-06 a ARQ-10 y de migraciones reconciliadas |
| ARQ-06 | PARCIAL | Dictaminación ya decide 16 operaciones internas; los actos siguen en Expediente | Traslado de datos sin reconciliar; no activar escritor nuevo |
| ARQ-07 | PARCIAL | Formalización decide ministraciones, adhesión, cotizaciones y seguimiento | Contrato, pedidos y libro siguen en Expediente |
| ARQ-08 | PARCIAL | Métricas calcula indicadores y pases de cierre | El acto de cierre y la custodia documental siguen en Expediente |
| ARQ-09 | PARCIAL | Escritor único vigente: Expediente; bloqueo por partida y libro serializado | Falta dimensión de ejercicio y reconciliación; decisión de negocio |
| ARQ-10 | PARCIAL | Errores de dominio, rollback y bloqueos conservados; publicación repetida ya no duplica listas en Convocatorias | Falta reanudación del lado del Orquestador |
| ARQ-11 | BLOQUEADO | Cuatro `negocio.py` sin montar ni consumidores; 33 operaciones históricas | No hay reemplazos funcionales para retirarlos |
| ARQ-12 | COMPLETO | `platform-api` solo tiene READMEs, no está en Compose ni tiene consumidores; el Visor activo es `modules/probosque/backend` | Se conserva como referencia histórica sin función operativa |
| ARQ-13 | BLOQUEADO | No hay reglamento ni manual acreditado en el repositorio | Faltan autoridad, integrantes, reglas de aval y campos |
| ARQ-14 | BLOQUEADO | No hay reglas acreditadas de vivero en el repositorio | Faltan especies, cantidades, vales y excepciones |
| ARQ-15 | PENDIENTE | Las suites, OpenAPI, Alembic y Docker ya se validaron por separado | Falta levantar el entorno aislado completo y ejecutar E2E |

Hallazgos funcionales atendidos:

- **BUG-001, CORREGIDO.** La convocatoria exige un programa desde su creación y no permite retirarlo; el frontend no desmarca el programa y bloquea el guardado sin selección. Pruebas: creación sin programa 422, dos programas 422, programa desconocido 422, parche a lista vacía 422.
- **BUG-002, CORREGIDO.** Se descargó el Catálogo Nacional de Códigos Postales de SEPOMEX desde la fuente oficial (14 MB, formato latin-1 separado por barras) a `data/catalogo_postal/`, fuera de Git. Se agregó `infra/catalogos/descargar_cp.sh`, la carga del catálogo en Expediente, la validación de existencia y congruencia de entidad, municipio y colonia, el endpoint interno `/interno/v1/catalogos/codigo-postal/{codigo}`, su reenvío en el Orquestador y el autocompletado en el formulario con selección de colonia. Cinco pruebas nuevas con un catálogo de ensayo; el archivo oficial se verificó localmente. No se versionó el catálogo.
- **BUG-003, CORREGIDO.** La edad se calcula por años cumplidos, se rechazan fechas futuras y menores de 18 años, y la denominación jurídica no se valida como persona física. Frontend y backend aplican la regla. Seis pruebas nuevas.
- **BUG-004, PARCIAL.** Confirmado que un shapefile con varios anillos o polígonos se recortaba al primero. Ahora se rechaza con 422 en lugar de perder datos, se cierra el anillo si falta el vértice final y la actualización PostGIS solo se ejecuta en PostgreSQL. Se probó la persistencia de archivos, WKT, superficie y descarga. No se reprodujo el caso exacto de PSAHEM porque no se dispone de su shapefile.
- **BUG-005, CORREGIDO sin validación normativa.** El documento `certificado_manejo` de PSA se perdió en `1cc365d`. Se restauró como opcional y pendiente normativo mediante `Documento.clase`, sin exigirlo a todos. Su obligatoriedad o condicionalidad requiere la auditoría de la RO.

EXT-10: se agregó `.github/workflows/validacion.yml` con suites de servicios, arquitectura, frontend, Compose, heads de Alembic y construcción de dos imágenes. Su sintaxis YAML se validó; no se ejecutó en un runner remoto.

### ARQ-10 · Recuperación persistente de la publicación

- Operación persistente en `orquestador.operacion_publicacion` (migración `20261216_0005`), identificada por huella del cuerpo y con estado `pendiente`, `expediente_confirmado` o `completado`.
- Expediente registra la respuesta confirmada en `publicacion_operacion` (migración `20261216_0039`) y devuelve la misma respuesta ante un reintento con el mismo `X-Operacion-ID`.
- Convocatorias deduplica por `X-Operacion-ID` además de por huella del PDF.
- La saga reanuda desde el estado persistido: no repite Expediente si ya confirmó y no duplica listas si Convocatorias ya aplicó.
- Pruebas nuevas: cinco en Orquestador (fallo antes de Expediente, fallo entre servicios, respuesta perdida, concurrencia y reinicio) y una en Expediente (operación repetida sin duplicar actos, libro ni archivos). La prueba de Convocatorias ahora verifica la deduplicación por operación con un PDF distinto.
- Migraciones aplicadas y servicios reiniciados en el entorno aislado: Expediente `20261216_0039 (head)`, Orquestador `20261216_0005 (head)`, salud 200.

### MIG-01 · Transferencia del dictamen jurídico a Dictaminación

Se transfirió la propiedad funcional y de persistencia del dictamen jurídico desde Expediente Digital hacia Dictaminación, sin implementar todavía el dictamen técnico ni la resolución financiera. Rama `epic/refactorizacion-dominios-programas`, sin publicar.

**Propietario efectivo.** Dictaminación decide la marca y la transición `recibida -> dictaminada_juridico`, valida la revisión documental y persiste el acto en su propia base:

- `dictamen_juridico` conserva el acto vigente por solicitud con marca, estado, criterio, revisión finalizada, emisor, versión monótona, referencia documental, estado previo y origen.
- `dictamen_juridico_evento` registra emisiones, documentos, reversiones e importaciones con `X-Operacion-ID` único. La repetición de una operación devuelve el resultado original; reutilizarla para otro expediente o responsable se rechaza con 409.
- Invariantes: una sola marca `procedente` o `no_procedente`; solo desde `recibida`; cobertura exacta de la documentación legal; versiones de borrador coincidentes; nota obligatoria en documentos rechazados; un dictamen procedente no admite taches; el acto vigente no se duplica.
- Migración `20261216_0003` en Dictaminación. Reversión con `downgrade` probada.

**Custodia y proyección.** Expediente Digital conserva los documentos y el FO-PB-505. No decide la marca ni el estado: aplica el acto confirmado en `dictamen_juridico_proyeccion`, genera el PDF, mantiene la copia de lectura de la solicitud y permite restaurar el estado anterior. Su endpoint anterior de dictamen responde 410 y no escribe. Migración `20261216_0040`. No hay escritura dual.

**Orquestador.** La ruta pública `POST /api/tramite/v1/solicitudes/{id}/dictamen-juridico` se conserva con los mismos campos y forma de respuesta. Ejecuta la saga: contexto del custodio, acto idempotente en Dictaminación, materialización en Expediente y confirmación documental. Un reintento reutiliza la misma operación y no duplica actos ni documentos. Si la materialización falla, el acto queda registrado y el reintento lo reanuda.

**Exportación e importación.** Expediente exporta en solo lectura el histórico jurídico con marca, revisión, versión, documento y hash. Dictaminación importa por lote y huella sin pisar actos vigentes del nuevo escritor, reconcilia identificadores, marcas, conteos y documentos, y revierte únicamente los lotes intactos. `infra/migracion/dictamen_juridico.py` ejecuta el manifiesto con opciones de ensayo, reconciliación y reversión.

**Validación local.** Línea base 412 pruebas. Se agregaron 22 pruebas de servicios: 7 en Dictaminación (invariantes, persistencia, idempotencia, concurrencia, migración, importación y reversión), 6 en Expediente (contexto, proyección, custodia, permisos, escritor anterior, exportación y migración) y 9 en Orquestador (saga, reintento, permisos, rechazo y manifiesto). Servicios: 429 aprobadas. Auditoría: 6 aprobadas con el inventario regenerado. Total 435. La regresión de Convocatorias (30), Formalización (42) y Métricas (15) se mantuvo.

**Validación en el entorno aislado `fepi-ref-67201f3-fgdm2ste`.** Imágenes de Orquestador, Expediente y Dictaminación construidas de nuevo; cabeceras Alembic `20261216_0005`, `20261216_0040` y `20261216_0003`; salud 200 en los tres servicios. Con expedientes sintéticos nuevos de los cinco programas se verificaron:

- Dictamen procedente en CC, PSA, RHF, PS y MFS, con acto persistido en Dictaminación, FO-PB-505 custodiado en Expediente y escritor anterior en 410.
- Dictamen no procedente en PSA con nota jurídica persistida.
- Permisos: el área técnica recibe 403.
- Idempotencia: dos envíos con la misma operación devuelven el mismo acto y el mismo documento.
- Concurrencia: dos envíos simultáneos producen un solo acto y un solo documento.
- Reversión: estado `recibida`, marca vacía y FO-PB-505 retirado; un nuevo dictamen posterior funciona.
- Migración: cinco actos históricos exportados, importados, reconciliados, revertidos (la reconciliación detecta la reversión) y reimportados hasta cuadrar.

**Siguiente bloque pendiente.** MIG-02, dictamen técnico. No se inició. La resolución del Comité y los actos financieros siguen en Expediente hasta su bloque propio.

### MIG-02 · Transferencia del dictamen técnico

- Dictaminación es el propietario de la decisión técnica: `dictamen_tecnico` conserva marca, estado, gabinete, superficie, justificación, fundamentación, excepciones, emisor, versión, datos previos y referencia documental. `dictamen_tecnico_evento` registra la bitácora idempotente. Migración `20261216_0004` con reversión probada.
- Expediente conserva el FO-PB-505 técnico y la proyección de `validacion_superficie.dictamen_superficie`, `dictamen_tecnico` y estado. Su escritor anterior responde 410. Migración `20261216_0041`.
- El Orquestador mantiene la ruta pública y ejecuta la saga idempotente. Un reintento conserva la operación.
- Pruebas nuevas: 6 en Dictaminación (invariantes de superficie y procedencia, puntuación de PSA/MFS, conceptos de RHF, permisos, idempotencia, documento, reversión e importación) y 1 en Orquestador (saga técnica). Se adaptaron las pruebas de superficie y bandejas de Expediente para usar la proyección, conservando sus aserciones funcionales. Dictaminación 69, Expediente 234, Orquestador 46.
- Entorno aislado: migraciones `20261216_0004` y `20261216_0041` aplicadas; CC, PSA, RHF, PS y MFS dictaminados en lo técnico, acto persistido, documento custodiado y escritor anterior en 410.

### MIG-03 · Transferencia de la sesión del Comité

- Dictaminación decide el quórum, la asistencia y la votación con las políticas por programa y persiste `sesion_comite` (programa, sesión, acuerdo, fecha, asientos y evaluación) con versión y bitácora idempotente `sesion_comite_evento`. Migración `20261216_0005` con reversión probada.
- Expediente conserva el PDF del acta. Su ruta anterior responde 410 y la materialización recibe la evaluación ya confirmada. El Orquestador mantiene la ruta pública y ejecuta la saga.
- Exportación, importación, reconciliación y reversión por lote implementadas y probadas. No se inventaron votos históricos: el acta nueva se registra con los asientos capturados.
- Pruebas nuevas: 3 en Dictaminación (quórum, acta, idempotencia, reversión e importación) y 2 en Orquestador (saga y permisos). Se adaptó la prueba de acuse de Expediente. Dictaminación 72, Expediente 234, Orquestador 64.
- Entorno aislado: acta CC con PDF custodiado, repetición idempotente, reversión y nuevo acuerdo validados.

### Corte de finalización integral · estado tras MIG-02

Este corte conserva la rama `epic/refactorizacion-dominios-programas`, sin push ni merge, y las 51 bajas preexistentes de `scripts/` fuera de los commits. MIG-01 y MIG-02 están implementados, probados en el entorno aislado y documentados arriba.

| Bloque | Estado | Motivo o evidencia |
|---|---|---|
| MIG-03 Sesiones del Comité | COMPLETO | Acta persistida en Dictaminación (`sesion_comite`, migración `20261216_0005`), PDF materializado en Expediente con escritor anterior en 410, saga en el Orquestador, exportación/importación/reconciliación/reversión y validación aislada |
| MIG-04 Resoluciones | PENDIENTE | Depende de MIG-03 y del corte del libro. `ResolucionComite` sigue en Expediente; el histórico requiere conciliación con listas, presupuesto y documentos |
| MIG-05 Contratos y compromisos | PENDIENTE | Requiere el traslado del libro y la conciliación de importes, claves y documentos de Formalización |
| MIG-06 Pedidos y ministraciones | PENDIENTE | Depende de MIG-05 y del libro serializado |
| MIG-07 Seguimiento | PENDIENTE | Depende de MIG-06 y de las marcas de periodo |
| MIG-08 Libro presupuestal | PENDIENTE | Requiere dimensión de ejercicio, liberaciones y conciliación de saldos. No se asignan ejercicios sin evidencia |
| MIG-09 Métricas y cierre | PENDIENTE | Depende del acto de cierre y de la custodia documental; el padrón ya se calcula en Métricas |
| MIG-10 Retiro histórico | PENDIENTE | Requiere que los cuatro `negocio.py` no montados tengan reemplazo funcional |
| ARQ-13 Comisión PSAHEM | BLOQUEADO | No existe en el repositorio un reglamento o manual acreditado que defina integrantes, quórum, votos o campos |
| ARQ-14 Viveros RHF | BLOQUEADO | No existe una fuente normativa acreditada de especies, cantidades, vales o excepciones |

Comprobaciones de este corte: Convocatorias 30, Dictaminación 72, Expediente Digital 234, Formalización y Seguimiento 42, Métricas y Cierre 15, Orquestador 64 y auditoría 6: 463 pruebas aprobadas. Frontend: cinco ejecutores y build de TypeScript y Vite aprobados. Los puertos internos siguen siendo una exposición de desarrollo con token compartido; no se resolvió un modelo de identidad por servicio ni mTLS. La validación multisesión con dos cuentas simultáneas de la misma unidad no se ejecutó; la concurrencia probada usa dos peticiones simultáneas sobre el mismo acto.

### Corte de finalización · libro por ejercicio, resoluciones y Comisión PSAHEM

Se conserva la rama `epic/refactorizacion-dominios-programas`, sin push ni merge, y las 51 bajas preexistentes de `scripts/` fuera de los commits. La huella del índice permanece en `6aa18f17...c62643`.

#### MIG-08 · primer incremento del libro presupuestal

- El libro sigue en Expediente Digital como escritor único vigente. El traslado de la propiedad a Formalización y Seguimiento no se activó: requiere conciliación institucional de saldos históricos.
- `movimiento_presupuesto` incorpora `ejercicio`, `fuente` y `operacion_id` (migración `20261216_0042`). La migración clasifica en 2026 solo los movimientos fechados dentro del único libro con referencias observadas; los demás quedan nulos y en `movimiento_presupuesto_revision`. No se usa el reloj del servidor.
- `uq_bolsa_asignada` era único por programa y habría impedido la bolsa de un segundo ejercicio. La migración `20261216_0044` lo sustituye por unicidad por `(programa, ejercicio)` y conserva la unicidad por programa para registros sin ejercicio. La restricción se reproduce en el ORM.
- Lectura y escritura por ejercicio: `GET /finanzas/presupuesto?ejercicio=`, asignación, adecuación, aportación y reintegro separados por ejercicio. Un ejercicio sin bolsa no hereda la base de 2026.
- Idempotencia: la misma `operacion_id` con otro contenido se rechaza con 409. La liberación explícita de marcas (`lista_liberada`) permite liberación parcial, cancelación y reasignación sin inferir bajas de listas más cortas.
- La publicación de listas valida la bolsa bajo el mismo bloqueo de partida antes de escribir actos en otro servicio.
- H03, corregido: el cierre usa las mismas marcas publicadas que pedidos y entregas. Antes cotizaba con `{}` y podía exigir una segunda ministración que la bandeja de pedidos no ofrecía. Prueba nueva en `test_cierre.py`.
- Pruebas del libro: aislamiento por programa y ejercicio, ejercicio sin base heredada, insuficiencia, dos asignaciones, reintento idempotente y clave incompatible, liberación parcial, cancelación, reasignación, conciliación, tope de publicación y fuente de financiamiento.

#### MIG-04 · resoluciones del Comité

- Dictaminación es el propietario. `resolucion_comite` guarda el acto con versión, vigencia e historial; `resolucion_comite_evento` es la bitácora idempotente y `publicacion_resolucion` conserva la respuesta de un lote completo (migración `20261216_0006`).
- La emisión individual valida elegibilidad, sesión, acuerdo, motivo y fecha. La publicación valida el lote completo con las reglas ya existentes de `general/listas.py` y persiste todos los actos en una transacción. Una solicitud que conserva su lugar reutiliza el acto vigente.
- Expediente conserva la custodia documental. `resolucion_comite` es la proyección de lectura: `acto_id`, `version_acto` y `origen_acto` (migración `20261216_0043`). Las filas históricas quedan con `acto_id` nulo. No hay escritura dual.
- Rutas: `POST /interno/v1/resoluciones-comite`, `POST /resoluciones-comite/publicacion`, `GET /{solicitud_id}`, `GET /{solicitud_id}/historial`, `POST /{solicitud_id}/reversion`, exportación, importación, conciliación y reversión por lote.
- `infra/migracion/resolucion_comite.py` ejecuta el manifiesto de solo lectura, importación idempotente, reconciliación y reversión. La reversión no revierte actos nuevos posteriores a la importación.
- La resolución individual conserva la regla de una sola resolución vigente: un segundo envío solo se acepta como reintento con `X-Operacion-ID`; sin él responde 409.
- Pruebas: 5 nuevas en Dictaminación y 2 nuevas en Expediente, además de las adaptadas.

#### ARQ-13 · Comisión de Verificación Técnica de PSAHEM

- Fuente normativa verificada: Reglamento Interno del Comité Técnico del FIPASAHEM, artículos 31 a 34 (última reforma publicada el 14 de octubre de 2022). La integración del artículo 33 es de dos representantes de PROBOSQUE, uno de la CONAFOR y uno de la Comisión del Agua del Estado de México. El Reglamento no fija quórum ni votación: no se modelaron.
- Dictaminación persiste `verificacion_comision` y su bitácora (migración `20261216_0007`): visita, acuerdo, fecha, puntaje avalado, aval, integrantes, Anexo Técnico verificado, observaciones, irregularidades informadas al Comité Técnico y referencia documental.
- Reglas: solo PSAHEM; exige dictamen jurídico procedente y técnico factible; asientos del catálogo sin repetir persona; el aval coincide con el puntaje técnico; no avalar exige observaciones.
- Rutas internas en `/interno/v1/comisiones-psahem`, reenvío en el Orquestador y pantalla `/tramite/comision` del área técnica.
- No se confunde la puntuación de gabinete con la verificación de la Comisión ni se atribuyen facultades del Comité Técnico.
- Pruebas: 5 nuevas en Dictaminación.

#### ARQ-14 · Viveros y control de planta de RHF

BLOQUEADO por falta de fuente normativa legible. La URL acreditada de las Reglas de Operación RHF 2026 (`http://probosque.edomex.gob.mx/sites/probosque.edomex.gob.mx/files/files/convocatorias/2026/RestHidrologicoFtal/RORestHidrolgico-Ftal2026.pdf`) responde con una página del Web Application Firewall y no con el PDF. Los fragmentos recuperados de ejercicios anteriores no acreditan especies, cantidades, vencimientos ni excepciones del vivero 2026. No se inventaron reglas.

#### EXT-05 · exposición de puertos

- Los puertos publicados del Compose principal se restringieron a `127.0.0.1`. La configuración aislada de desarrollo se conserva. La identidad por servicio (hoy token interno compartido) sigue pendiente: no se declaró resuelta.

#### Validación en el entorno aislado `fepi-ref-67201f3-fgdm2ste`

- Compose de demostración con el override aislado existente en `/private/tmp/fepi-ref-67201f3.FGDm2stE/aislado.yml`; proyecto y bases independientes.
- `alembic current` coincide con `alembic heads` en PostgreSQL real: Expediente `20261216_0044`, Dictaminación `20261216_0007`, Orquestador `20261216_0005`.
- Salud 200 en los tres servicios.
- Libro: alta de bolsa 2027 (201) sin alterar 2026 (techo 7 941 680, queda 7 935 680). Conciliación 2026 sin diferencias.
- Comisión: acto PSAHEM de la solicitud 27 persistido y repetido idempotente con la misma operación.
- Resolución de la solicitud 26: acto en Dictaminación (`id 1`, versión 1) y proyección en Expediente (`acto_id 1`, `version_acto 1`); reintento con la misma operación 201 y sin ella 409.

#### Conteo de este corte

Convocatorias 30, Dictaminación 82, Expediente Digital 246, Formalización y Seguimiento 42, Métricas y Cierre 15, Orquestador 64. Total de servicios 479. Frontend: compilación TypeScript y Vite aprobada y cinco ejecutores aprobados.

Pendiente en el alcance de finalización: MIG-05, MIG-06, MIG-07, MIG-09 y MIG-10; la activación histórica del libro en Formalización; la identidad por servicio; la validación multisesión con cuentas distintas; y ARQ-14, bloqueada por el documento normativo.

#### Visor Forestal y auditoría en este corte

- Visor Forestal (`modules/probosque/backend`): 74 aprobadas y las mismas 5 fallidas. La causa reproducida es la base de datos forestal inaccesible desde el host (`localhost:5432` rechaza la conexión); el endpoint responde 503 de forma segura. No es una regresión local. Las pruebas requieren el almacén de datos forestales y un ejecutor de pruebas dentro de la red aislada, que la imagen del backend no incluye.
- Auditoría: 5 pruebas estáticas aprobadas tras regenerar `auditoria/inventario_arquitectura.csv`. La prueba de navegador aprobó al apuntar al frontend aislado con `AUDIT_FRONTEND_URL=http://127.0.0.1:18973`.
