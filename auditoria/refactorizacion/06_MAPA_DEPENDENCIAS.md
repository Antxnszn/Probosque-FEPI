# Dependencias y propiedad de escritura

## Estado inicial

| Origen | Destino | Contrato o acoplamiento observado | Consistencia |
|---|---|---|---|
| Vite o Nginx | Orquestador | `/api/tramite/v1` y cuenta del cliente | Token del trámite |
| Orquestador | Convocatorias | `convocatorias_proxy.reenviar`, consulta de solicitud y publicación | HTTPX y cabeceras internas |
| Orquestador | Expediente | `solicitudes_proxy.pedir`, consulta de envío y publicación | HTTPX, JSON, multipart y archivos |
| Orquestador | Otros tres servicios y visor | Salud y prueba de bus, visor solo salud | Autonomía por proceso |
| Expediente | PostgreSQL y disco propios | `solicitud` referencia lógica a convocatoria y cuenta. FK de documentos, personas, resoluciones, contratos, visitas y pedidos | Sin FK entre bases |
| Convocatorias | Sus tablas y archivos | `convocatoria`, `convocatoria_programa`, `documento_pedido`, `anexo` y listas en disco | El guardado en disco no forma parte de la transacción SQL |
| Orquestador | Su PostgreSQL | `cuenta`, `aviso` | No comparte sesiones con otros servicios |

La publicación consulta Convocatorias, manda a Expediente resolver y descontar, luego envía PDF y listas a Convocatorias (`solicitudes_proxy.py:216–253`). Un fallo del último paso puede dejar una resolución vigente. La misma sesión no debe reintentarse automáticamente. La capa de transporte actual también hace varias lecturas de identidad para enriquecer la respuesta.

En Expediente, `solicitudes` contiene representación de contrato, período, queja y reintegro. `formalizacion` se apoya en solicitudes, `entregas` en formalización, `pedidos` en entregas y reintegro, y `cierre` en todo el conjunto. Hay importaciones locales para aplazar ciclos. Se deben romper extrayendo políticas y adaptadores con dependencias unidireccionales.

## Presupuesto y transacciones

El escritor actual y único es **Expediente Digital**. La autoridad cubre disponibilidad, asignaciones de lista y pagos, pedidos, reintegros y futuros comandos de reserva, liberación y reasignación mientras no se haga el corte completo. La fuente es el conjunto ordenado de movimientos, su marca por solicitud y los actos asociados. El saldo mostrado se trunca en cero aunque el saldo interno pueda ser negativo. Ni React, ni Dictaminación ni Formalización pueden escribir el libro. Formalización es el destinatario de la futura migración indivisible de esta responsabilidad.

El código inicial descuenta solo aumentos de una marca previa. No revierte automáticamente reducciones, ni lleva un subsistema separado de reservas. Conservar ese comportamiento no certifica que sea correcto. El pedido guardado conserva su propio importe. Un abono de reintegro pertenece a la misma transacción que el depósito. No se debe sustituir un importe publicado por una cotización de referencia.

## Contratos previos al primer traslado

- Métricas recibe por lote los resultados de resolución, superficies candidatas, marcas técnicas indispensables, lecturas y pagos avisados. Devuelve conteos, indicadores y cifras de padrón por clave opaca. No necesita la identidad del solicitante, el predio, el folio, la CLABE ni archivos. La asociación con los datos identificables permanece en el adaptador autorizado para UIPPE.
- Para evaluar cierre se usan resultados de informe, paquete, reintegro, órdenes y la necesidad de segunda ministración, junto con el estado del expediente. La decisión no crea documentos ni escribe estados. La confirmación bloquea y relee el agregado de Expediente.
- El acceso HTTP a evaluaciones requiere credencial interna e identidad de servicio. Se conservan los permisos originales antes de serializar datos. Los cálculos no dependen de Redis, de tablas de otros servicios ni de las rutas históricas.

## Formalización antes del cambio de consumidor

- El contrato de ministraciones recibe superficie del dictamen, modalidades, cuencas, certificado, marca publicada, situación de la primera orden, evidencia y resultado de visita. Devuelve importe, corte, importes por orden y motivo de espera. La regla original de cierre consulta importes sin marcas. Se mantiene esa diferencia hasta reconciliar H03.
- La lectura de adhesión recibe fecha publicada, superficie y modalidad. Los nombres de predio, cuentas y archivos permanecen en Expediente. Compromisos, pedidos, entrega y reintegro se escriben allí en una sola transacción. La política de seguimiento evalúa superficie y pagos avisados y devuelve el movimiento propuesto sin escribir el libro.
- Las decisiones de lote se relacionan por referencia y se validan antes de escribir. Los comprobantes y pedidos previamente registrados preservan el importe histórico.

## Dictaminación antes del cambio de consumidor

- Las decisiones jurídica y técnica usan programa, etapa, marca y datos técnicos puntuales. La revisión versionada, responsables y PDF pertenecen al expediente. La respuesta contiene la marca normalizada, el criterio jurídico, superficies y gabinete. El consumidor valida antes de sustituir documentos.
- Los pares de dictámenes se evalúan por lote. El Comité recibe las opciones admitidas. La publicación se evalúa contra los estados bloqueados, la resolución vigente, los topes, la audiencia y el acuerdo, antes de actualizar vigencias, adjuntar PDF o afectar el libro. El rechazo debe conservar el estado, mensaje y código anteriores.
- El quórum, asientos, votos y reglamento de la sesión se resuelven en Dictaminación. Expediente se encarga de renderizar el documento. El acuse de sesión sin expediente utiliza la clave de programa del acta, previa validación.

## Dependencias después de ARQ-01 a ARQ-04

| Origen | Destino | Contrato observado |
|---|---|---|
| `api/rutas/*` | `aplicacion/`, `general/`, `programas/`, `infraestructura/` | Conversión HTTP y coordinación del caso de uso |
| `aplicacion/*` | `general/`, `programas/`, `infraestructura/` | Coordinación sin FastAPI; en Convocatorias no accede a la capa API |
| `infraestructura/clientes/*` | Contratos de frontera y configuración propia | HTTP interno con token de servicio y traza |
| `infraestructura/persistencia/*` | Modelos y reglas de dominio | Única puerta de escritura del libro y consultas del agregado |
| `infraestructura/documentos/*` | Modelos, plantillas y reglas de programa | Generación de PDF y formatos oficiales |
| `general/` y `programas/` | Solo entre sí | Sin tecnologías web ni acceso a datos |

Comprobación estática: no hay ciclos de importación en los cinco servicios, el dominio no importa capas externas, `infraestructura/` no importa `api/` ni `aplicacion/`, ningún servicio importa código interno de otro y todos los routers declarados están montados. Las pruebas de cada servicio lo verifican con `infra/pruebas/arquitectura.py`.

## Fronteras transaccionales después de la consolidación

- `aplicacion/` coordina la transacción y confirma con `Session.commit`; `infraestructura/persistencia/` conserva el bloqueo por partida y la única escritura del libro.
- Los routers no abren transacciones nuevas: llaman un caso de uso por petición y traducen la respuesta.
- Se conservan `pg_advisory_xact_lock`, `with_for_update`, los rollbacks ante error y la limpieza de archivos creados antes de confirmar.
- No se agregaron escrituras duales ni transacciones distribuidas. El escritor de cada agregado sigue siendo el mismo.
