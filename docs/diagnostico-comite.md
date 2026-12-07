# Diagnóstico inicial del módulo del Comité

Fecha: 2026-12-03. Referencia de código: `9fba675a47c916b7b5f3864b552b39ca1efae38e`.

## Incompatibilidades

- El expediente activo guarda los dictámenes en `solicitud`; el servicio de dictaminación contiene modelos y operaciones distintos, pero su aplicación no monta ese router. Conectar el código anterior sin integración produciría dos fuentes de verdad.
- El flujo activo impide registrar el dictamen técnico si el jurídico es no procedente. La regla inicial exigía ambos dictámenes incluso para una resolución no aprobada; existe una propuesta posterior para tratar este caso, aún pendiente de validación funcional.
- El Comité no está incluido en los roles que pueden consultar solicitudes en el servicio activo. La resolución anterior permite una transición posterior de lista de espera a beneficiario y carece de los campos y de la unicidad requeridos.
- Los servicios internos confían en una clave compartida y cabeceras de identidad; la configuración de desarrollo expone expediente digital y contempla un valor predeterminado para esa clave. Es preciso considerar esta frontera al garantizar la autorización.

## Línea base

- `npm test`: 7/7 pruebas del visor aprobadas tras instalar las dependencias con `npm ci`.
- `npm run build`: falla por cinco errores TypeScript preexistentes en `PuertaCuentas.tsx` y `Solicitudes.tsx`.
- Inicialmente `uv` no estaba disponible; la línea base posterior se detalla a continuación.

## Archivos previsibles para la implementación

Según la solución elegida, serán necesarios cambios en el frontend de trámite y rutas, el proxy del orquestador, expediente digital, sus migraciones y pruebas. No se propone montar ni modificar el router inactivo de dictaminación. La validación de resultados está pendiente de decisión funcional.

## Ampliación del 3 de diciembre

### Dictamen jurídico y correcciones

En el flujo activo, la Delegación solo puede pedir corrección mientras la solicitud está `enviada`. La subsanación devuelve la solicitud al solicitante y ocurre antes de la recepción. El dictamen jurídico exige estado `recibida` y lo cambia a `dictaminada_juridico`; no se encontró en los routers montados una transición para corregir, reabrir o reevaluar ese dictamen. El técnico exige que el jurídico sea procedente. Por tanto, el resultado no procedente queda definitivo en la implementación examinada; esto no demuestra que sea definitivo conforme a la normativa o a un procedimiento externo. La nueva propuesta de reglas del Comité está pendiente de validación y no se ha implementado.

### Fuente de información y preparación

El router activo `services/expediente-digital/app/solicitudes.py`, montado en su `main.py` y expuesto por el proxy de solicitudes del orquestador, es la fuente operativa actual de solicitudes, campos de dictámenes, revisiones y referencias a documentos. La tabla `solicitud` conserva las marcas `dictamen_juridico` y `dictamen_tecnico`; `documento_solicitud` referencia los PDF en el volumen documental del expediente. El router `negocio.py` de dictaminación no está montado; no se propone montarlo ni sincronizar sus tablas.

Cambios mínimos por diseñar y probar, sin implementación todavía:

1. Incorporar permisos explícitos de Comité en el control de vista del expediente y en el proxy, restringidos a los estados apropiados; proteger también los nuevos endpoints y las rutas de interfaz.
2. Reutilizar la serialización existente de solicitud, personas, refrendos, revisiones, documentos, geometría y marcas de dictamen. Usar los endpoints actuales de archivo y shapefile, sujetos al mismo control de vista. El modelo de cuenta tiene nombre y puesto, pero no un campo general de área administrativa; identificar una fuente real antes de mostrarla.
3. Definir una migración aditiva y reversible para una resolución por solicitud, con clave foránea local, restricción única, campos del acuerdo, identificador de responsable y fecha de registro. La opción coherente con la fuente activa es que expediente digital sea dueño de la resolución y su evidencia; requiere revisar el contrato antes de aplicarla. La restricción única y una transacción deben cubrir solicitudes concurrentes. No modificar los dictámenes.
4. Guardar el PDF real mediante el almacenamiento documental existente y su registro documental, con validación de contenido y manejo de limpieza ante fallos: la escritura a disco y la transacción SQL no son atómicas entre sí. No exponer una resolución parcial.
5. Crear consulta de bandeja, expediente, resolución y listados consolidados con datos almacenados, sin publicar resultados. Las reglas de habilitación y registro quedan bloqueadas hasta la validación funcional.

### Seguridad entre servicios

El orquestador autentica la cuenta y construye cabeceras internas. Expediente digital comprueba `X-Interno` y confía en las cabeceras de identidad y puesto recibidas. Compose publica el puerto 8012 del expediente y el 8013 de dictaminación en el anfitrión, sin limitar explícitamente la interfaz; varios servicios comparten un valor de desarrollo predeterminado para la clave interna. No hay contenedores del proyecto activos al momento de la revisión, por lo que no se probó conectividad de red real.

Prueba local en proceso con `TestClient`, router real y sesión de base de datos sustituida por una vacía: sin clave interna se recibió 401; con la clave configurada y una identidad de Comité declarada en cabeceras se recibió 200. Esto demuestra que quien conoce la clave puede declarar identidad ante el servicio; no demuestra una explotación desde la red actual ni acceso a datos reales. La protección depende de mantener secreta la clave y controlar la red.

Propuesta mínima para revisar antes de aplicar: retirar la publicación al anfitrión de los puertos internos que no la requieran, conservando la red privada entre contenedores; exigir una clave compartida no predeterminada en despliegues reales; y mantener las validaciones de sesión y rol en el orquestador y de puesto en expediente. Verificar antes los usos operativos y de diagnóstico de esos puertos. Una clave compartida no autentica individualmente al usuario frente a expediente y no protege frente a otro servicio que conozca la clave; una identidad firmada por solicitud sería un cambio adicional, no incluido aquí.

### Entorno y resultados de pruebas

Se instaló `uv 0.13.12` temporalmente en `/private/tmp/fepi-uv/bin`, con Python 3.12.13 y entornos y caché temporales. Los dos módulos con lock se ejecutaron con `--locked`, sin modificar sus locks. Los seis servicios carecen de lock en el repositorio: se copiaron a una carpeta temporal y se resolvieron sus dependencias declaradas allí; los resultados son una resolución puntual, no reproducibilidad garantizada. Las pruebas de servicios usaron pytest 9.2.0; los módulos con lock, pytest 9.1.1. Apareció una advertencia de deprecación de Starlette/TestClient en los servicios.

| Proyecto | Resultado | Detalle |
| --- | --- | --- |
| Backend PROBOSQUE | 69 aprobadas, 5 fallidas | 74 recolectadas. Las cinco fallidas son `test_get_annual_stats_and_validation`, `test_get_loss_stats`, `test_get_layers`, `test_transition_stats_and_municipal_changes` y `test_hansen_loss_stats_and_layer_persistence`; cuatro recibieron 503 y la última registró conexión rechazada a PostgreSQL. No se puede atribuir cada 503 exclusivamente a la base sin una ejecución con la infraestructura y datos necesarios. |
| Satelital | 6 aprobadas | 6 recolectadas. |
| Orquestador | 2 aprobadas, 1 fallida | `test_negocio_pendiente` espera 501 para POST a cuentas y recibe 401. |
| Convocatorias | 2 aprobadas | Pruebas de salud y operación pendiente. |
| Expediente digital | 2 aprobadas | Pruebas de salud y operación pendiente; no cubren el flujo de solicitudes. |
| Dictaminación | 2 aprobadas | Pruebas de salud y operación pendiente. |
| Formalización y seguimiento | 2 aprobadas | Pruebas de salud y operación pendiente. |
| Métricas y cierre | 2 aprobadas | Pruebas de salud y operación pendiente. |
| Frontend | 7 aprobadas | Pruebas del visor; no cubren Comité. La compilación falla según el detalle siguiente. |

No se arrancó ni modificó una base de datos para ejecutar pruebas que contienen escrituras. Los fallos son de la línea base anterior a cualquier implementación del Comité.

### Errores TypeScript: propuesta sin aplicar

1. `PuertaCuentas.tsx:13`, TS6133: quitar de la importación el símbolo `campo`, que no se usa como variable.
2. `PuertaCuentas.tsx:278`, TS6133: quitar la prop `cuenta` de `AdminCuentas` y de su llamada, pues no se utiliza dentro del componente.
3. `PuertaCuentas.tsx:283`, TS6133: retirar el estado `aviso` y su renderizado condicional, ya que `setAviso` nunca se invoca y el valor siempre está vacío. Confirmar que no exista una funcionalidad prevista antes de hacerlo.
4. y 5. `Solicitudes.tsx:416` y `:1497`, TS2345: el puesto de la cuenta puede ser `null`; ampliar el parámetro de `esDictamen` a `string | null | undefined`, manteniendo sus comparaciones actuales. Esto corrige ambas llamadas sin cambiar el resultado para valores ausentes.

No se aplicaron estas correcciones ni se alteraron las pruebas.
