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
