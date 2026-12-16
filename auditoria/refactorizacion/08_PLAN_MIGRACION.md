# Migración progresiva y reversión

## Extracción sin traslado de datos

1. Congelar la aplicación inicial, firmas de cada método y casos de regresión antes de cambiar llamadas. Separar funciones puras de la gestión de sesiones, PDF y archivos. Probarlas contra el resultado anterior.
2. Crear contratos internos para decisiones con entradas explícitas. Dictaminación recibe hechos del expediente y de la sesión. Formalización recibe superficie, modalidad y marcas económicas. Métricas recibe las proyecciones mínimas necesarias. Los servicios devuelven decisiones o rechazos sin alterar persistencia. Los consumidores comprueban la respuesta y el rol.
3. Desplegar primero los proveedores y comprobar su esquema, autenticación y casos de rechazo. Cambiar el consumidor después. No montar el antiguo `negocio.py` para resolver rutas nuevas. Los DTO incompatibles y tablas aisladas no son una copia utilizable del agregado.
4. Ante una incompatibilidad, reinstalar el consumidor anterior y luego retirar la versión de proveedor nueva. Nunca alternar entre dos reglas mediante un fallback dentro de una petición. Conservar la base y los archivos intactos. Comparar contratos, matriz por programa y pruebas de endpoints antes y después.

## Corte físico posterior, condicionado

| Unidad indivisible | Dependencias | Condición antes de cambiar el escritor |
|---|---|---|
| Dictámenes y resolución vigente | Solicitud, JSON de revisión y superficie, documento, historial de vigencias, lista, presupuesto y aviso | Contrato de acto versionado, referencias documentales y reconciliación del histórico. No equiparar tablas por coincidencia de nombre |
| Formalización, visitas y pagos | Contrato, compromiso, entrega, pedido por orden, evidencia, visita, caso, acuerdo y movimiento | Reconciliar ID, solicitud, versión, dinero en centavos y especie por separado. Definir conciliación de ejercicios y autoridad de cada movimiento |
| Publicación interservicio | SQL de Expediente, PDF, anexo y versión de Convocatorias | Identificador idempotente de publicación, manifiesto de archivos con hash, confirmación y reanudación verificables |
| Cierre y quejas | Tres expedientes, documentos, evidencias, atención de queja y estado de solicitud | Verificar referencias, contenido, permisos y trazabilidad de cada acto, sin copiar archivos fuera de control |

- Preparar en una instancia aislada una exportación de solo lectura por contrato con versión y huellas. Inventariar historiales, referencias huérfanas, montos acumulados, marcas por solicitud y verificaciones de archivos. Definir una correspondencia explícita entre tablas antiguas y nuevas. Bloquear el corte ante diferencias.
- Importar únicamente en la base de destino mediante su propio proceso, en tablas nuevas y sin permisos de escritura desde el origen. Comparar conteos, vigencias, hashes y totales por programa y ejercicio. No ejecutar DDL destructivo ni reescribir migraciones aplicadas.
- Para cambiar de escritor, congelar comandos de esa unidad, drenar eventos, repetir conciliación y cerrar el permiso del escritor saliente antes de habilitar el entrante. Correlacionar comandos, registrar el resultado y probar reintentos sin dobles cargos. No se propone escritura dual.
- Para volver atrás, detener primero el destino y exportar sus actos nuevos por la misma clave. Reaplicar mediante el escritor original de forma idempotente y validar de nuevo saldos y documentos antes de reabrir. Si no se puede demostrar la reversión, mantener el escritor actual.
- Este corte físico requiere datos reconciliados y decisiones sobre el ejercicio y las liberaciones. Permanece pendiente. La batería sobre bases nuevas no simula la migración de datos del usuario.
