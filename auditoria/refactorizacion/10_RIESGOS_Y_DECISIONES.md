# Registro de riesgos y decisiones

Los informes localizados son `auditoria/ANALISIS_ESTRUCTURAL.md`, `auditoria/inventario_arquitectura.csv`, los registros de `auditoria/resultados` y `docs/{diagnostico-comite,comite-implementacion,validacion-comite-local}.md`. No se localizó un informe único con los seis incidentes completos. El 409 documentado en la validación anterior de resoluciones simultáneas no demuestra la causa de un 409 al reemplazar listas.

| ID | Incidente previo | Evidencia y tratamiento |
|---|---|---|
| H01 | Divergencia de presupuesto entre Finanzas, Comité y Área Técnica | `ListasVista.tsx:38–46,429–476,903–914,1075–1086` incluye valores iniciales y diferencia entre techo y saldo. Conservar pendiente hasta conciliar cifras del mismo ejercicio y lista |
| H02 | 409 al publicar otra lista | `comite.py:332–352,416–455` rechaza transiciones, acuerdo repetido y ausencia de cambios. El segundo commit independiente puede fallar. Se requiere el caso exacto antes de cambiar condiciones |
| H03 | Listas, pedidos y ministraciones inconsistentes | La marca máxima por expediente, el pedido persistido y la estimación sin marca no son equivalentes. Falta conciliación del histórico y validación funcional |
| H04 | Pantalla contractual inaccesible | `App.tsx:83–92` monta rutas de Finanzas y `Formalizacion.tsx` comprueba el puesto. La existencia de la ruta no garantiza visibilidad para una cuenta concreta. No confundir adhesión y contrato |
| H05 | Routers y código antiguo | 33 declaraciones sin montar, esqueleto platform-api y `orquestador/app/reenvio.py` sin importación encontrada. Conservar para revisión individual |
| H06 | 422 al cargar anexos de demo | No reproducido en el primer ciclo de cinco anexos. No cerrar sin identificar la carga concreta |
| H07 | 422 al crear otra convocatoria | Reproducido antes de los cambios. El seed intenta tres ciclos de cinco programas y hay unicidad global. No quitar la restricción para que pase |
| H08 | Compilación TypeScript | 11 diagnósticos de base documentados en 09. Tratar separadamente de cambios de reglas |
| H09 | Límite del inventario estático | El test que compara el CSV del usuario con las líneas actuales cambia tras editar el código. Conservar el CSV original y verificar la nueva matriz por separado |

## Decisiones

- La clave PSA se conserva. Las políticas de los cinco programas se eligen de forma explícita. No se agrega un sexto código para PSAHEM.
- El libro sigue en Expediente hasta poder migrarlo como unidad. No se crean movimientos, límites ni porcentajes por analogía con otros programas. El identificador del ejercicio no se infiere del día de ejecución.
- Los proveedores de decisiones no escriben en tablas ajenas. Las condiciones de rechazo se mantienen como parte del contrato, incluyendo los conflictos válidos.
- Un resultado faltante queda pendiente. Las pruebas con datos ficticios sirven para caracterizar el software, sin certificar una norma.

## Cambios de comportamiento identificados por separado

- **F01, medición de seguimiento.** En el árbol original, `medicion_visita` con PSA y `{"lluvia":"400"}` produjo `AttributeError` por ausencia de `Cuerpo.estado`. La nueva función recibe expresamente si se finaliza el informe. Una minuta periódica no lo finaliza. Valida el programa y los valores antes de escribir el PDF. El umbral de 0.25 ha sigue aplicando al finalizar el informe de restauración. Opciones y tramos mal tipados producen rechazo controlado.
- **F02, exclusión de operaciones del libro.** Se serializan en PostgreSQL las escrituras por partida y el depósito del mismo caso. El cambio previene carreras sin introducir nuevos importes o reservas. Se prueba por separado de la equivalencia en serie.
- **F03, programa desconocido.** Las operaciones que necesitan una política rechazan una clave sin registro con 422. La clave contractual del programa PSAHEM sigue siendo `PSA`. No se sustituye por otro programa.

- **F04, visita de cierre.** La conversión de la superficie acreditada rechazaba negativos pero admitía valores no finitos. Se rechazan antes del cálculo. Se bloquea la solicitud al registrar el resultado y al confirmar el pase documental, en la misma transacción del registro. Los umbrales históricos no cambiaron.
- La comprobación de cierre sigue calculando la segunda ministración sin marca de lista, como en `67201f3`. La bandeja de pedidos sí respeta la última marca. Unificar esos criterios exige decidir sobre importes ya publicados. Queda asociado a H03.

- **F05, montos mal formados.** Los importes no finitos o que Decimal no puede cuantizar al registrar la lista se rechazan con 422. El caso de prueba `NaN` comprueba la reversión de documentos y movimientos. No se cambió el redondeo histórico de centavos ni se introdujo una nueva regla para liberar reservas.

- **Compilación previa.** Se retiraron constantes y funciones sin consumidores en `Formalizacion.tsx` y `ListasVista.tsx`. Se especificó el tipo de las dos variantes del inventario en `especiesVisita.tsx` y se expresó la condición de existencia del controlador de revisión en `Solicitudes.tsx` para que TypeScript pueda estrechar el tipo. Sin desactivar comprobaciones ni cambiar las opciones del compilador.

### Decisión de compatibilidad de las listas

La pantalla calculaba el orden, el corte y el importe con `Number`, incluso cuando la fuente de saldo no contestaba y quedaban las bolsas iniciales en memoria. El cálculo de ministración monetaria usa `Decimal` y centavos. En PS la lista prorratea con Navidad a cuota cero y el cálculo de pago sin marca publicada la excluye. Se preservan ambas semánticas en la misma política. No se homologa esta diferencia sin una decisión de negocio. El límite del ajuste que se muestra al volver a consultar es la superficie asignada si existe, como en la vista original. El límite aceptado por el servicio sigue siendo el del dictamen.

### F06 · Presentación del saldo y actualización de la propuesta

Se retira el saldo sustitutivo de React y se rotula como disponible la cifra que representaba `queda`. Una consulta fallida deja la propuesta sin publicar y permite reintentar. El recálculo de una edición se presenta al confirmarse el ajuste en el servidor. Se mantiene la espera de 400 ms y se bloquea la firma mientras haya ajustes pendientes. Se conserva el acta en la sesión del navegador y el contrato de publicación. La nueva lectura no valida por sí sola la consistencia histórica de las asignaciones ni resuelve H01–H04.

### Alcance de los escenarios de demostración

Los casos de H01 y H03 son positivos en las cinco primeras listas con un beneficiario cada una. H02 sigue pendiente para cambios de lugar o fallos en el segundo servicio. H04 no se reprodujo con el rol Finanzas y las cinco resoluciones aprobadas. El resultado en la base de ensayo no cierra ninguno de estos hallazgos de la auditoría anterior.

**H10, catálogo público.** Se obtuvo 500 al pedir `/api/tramite/v1/programas`. El rastro mostró `KeyError: vigencia_inicio` en `convocatorias_proxy.py`. La función `con_lectura` del commit inicial pasaba cualquier lista a `aplicar_lectura`, incluidos los objetos que solo tienen clave y nombre.

### F07 · Catálogo sin fechas

Se corrigió el fallo H10 para devolver la colección de cinco claves y nombres de Convocatorias. Se mantuvo el requisito de sesión activa cuando hay credenciales y el rechazo de las cuentas inactivas. No se asignan fechas ni estado artificiales a los programas.

### F08 · Fallo de contrato entre servicios

Las respuestas internas etiquetadas como JSON e ilegibles, o sin lectura en la consulta que decide la apertura, se identifican como error de pasarela 502. Los rechazos válidos del servicio, incluidos 409 y 422, conservan el estado y contenido del transporte habitual. El despliegue requiere actualizar Convocatorias antes del Orquestador. La traza se genera en el borde de la plataforma y se propaga sin reenviar identificadores arbitrarios del cliente.

## Decisiones de ARQ-01 a ARQ-04

- **Capas y dependencia.** `general/` y `programas/` son dominio puro; `infraestructura/` implementa persistencia, transporte, archivos y documentos; `api/` convierte HTTP. La dirección es `api → infraestructura/dominio` y `infraestructura → dominio`. No se permite `dominio → api/infraestructura` ni `infraestructura → api`.
- **Contratos de frontera.** En Expediente Digital, `app/contratos/` sigue siendo un paquete neutral compartido por la API y los clientes HTTP internos. Moverlo a `api/` habría obligado a la infraestructura a depender de la capa API, contra la restricción anterior.
- **Capa de aplicación.** Solo se creó `aplicacion/` en Convocatorias, donde los casos de uso coordinan reglas, repositorio y archivos. En los demás servicios la coordinación permanece en el adaptador del endpoint o en funciones del router, sin reglas normativas nuevas.
- **Código histórico.** Los `negocio.py` no montados de Dictaminación, Formalización, Métricas y Expediente no se trasladan ni se activan. Se conservan con imports actualizados y se reservan para ARQ-11, tras verificar consumidores.
- **Inventario de auditoría.** `auditoria/framework/architecture.py` ahora descubre modelos y rutas en las capas nuevas. El CSV se regeneró porque la prueba está diseñada para detectar cambios estructurales; no cambia ninguna regla del sistema.
- **Alcance.** No se modificaron tablas, migraciones, datos, montos, porcentajes ni contratos públicos. El Orquestador no se reorganizó: su enrutamiento pertenece a ARQ-05.
- **Pendiente de ARQ-03.** Los routers de Expediente todavía coordinan transacciones y acceso a persistencia. Extraer esa coordinación exige una decisión sobre transacciones y contratos de error que no se tomó en este corte.

## Decisiones de la consolidación ARQ-01 y ARQ-03

- **Capa de aplicación explícita.** La coordinación de los casos de uso de Expediente y Convocatorias vive en `aplicacion/`. Es una capa real con transacciones, bloqueos y orquestación de clientes, no un directorio de cumplimiento.
- **Errores de dominio.** `aplicacion/` no usa FastAPI ni `HTTPException`. Expresa rechazos con errores de dominio que `api/errores.py` traduce a los mismos estados y mensajes anteriores. La taxonomía es `DatoInvalido` 422, `Conflicto` 409, `NoEncontrado` 404, `SinPermiso` 403 y `ArchivoDemasiadoGrande` 413.
- **Contratos estables.** Los nombres de función y las firmas de los endpoints se conservaron. La comparación de OpenAPI con `PYTHONHASHSEED=0` fue idéntica en los cinco servicios.
- **Contratos compartidos.** El paquete `contratos/` de Expediente sigue siendo neutral y compartido por la API y los clientes internos. Los DTO de los demás servicios están en `api/contratos.py`.
- **Autorización.** Las reglas puras de visibilidad y edición están en `general/acceso*.py`; el adaptador `api/dependencias.py` las convierte en rechazos HTTP. La autorización por puesto no se duplica en la aplicación.
- **Integridad.** No se cambiaron escritores, bloqueos, atomicidad, rollback, idempotencia ni propiedad de los datos. La coordinación se movió de archivo, no de transacción.
- **Históricos.** Los cuatro `negocio.py` no montados quedan como código histórico importable y sin consumidores. Se retiran en ARQ-11 tras revisar dependencias. Convocatorias no tiene histórico porque su `negocio.py` era el router activo.
- **Pruebas arquitectónicas.** Se ampliaron para detectar `main.py` con rutas, routers declarados sin montar, dominio que importa API o aplicación, infraestructura que importa aplicación, FastAPI en aplicación y `HTTPException` en aplicación.
- **Cobertura no ejecutada.** Frontend, E2E y prueba de humo de auditoría no se ejecutaron por falta de entorno aislado; no se declaran aprobados.

## Revisión EXT-01 a EXT-10

### EXT-01 · Convocatorias y programas

No se crearon carpetas particulares: los cinco programas no tienen diferencias acreditadas en Convocatorias. El catálogo de `programas/__init__.py` declara clave y nombre, y los requisitos de publicación, anexos, modalidades, vigencia y recepción son comunes en `general/publicacion.py` y `general/listas.py`.

Sobre `uq_programa_una_convocatoria`:

- La migración `20261208_0008` la creó como guarda técnica del modelo de una convocatoria por programa.
- La migración `20261212_0009` la retiró de la base "sin modificar convocatorias" para admitir convocatorias históricas.
- El modelo ORM y `aplicacion/convocatorias.py` todavía la aplican. La base y la aplicación difieren.
- No se acreditó que sea una regla normativa. Es una restricción técnica heredada del ejercicio único. Sustituirla por una regla por ejercicio requiere decisión de negocio.
- No se eliminó. Se documentó en el modelo y en el caso de uso. La restricción `UniqueConstraint("convocatoria_id", "programa")` sigue evitando duplicados dentro de una convocatoria.

### EXT-02 · Ejercicios fiscales

La prueba arquitectónica ahora rechaza inferir el ejercicio con `.year` sobre `date.today()`, `datetime.now()` o `utcnow()`. El código actual no lo hace. Persisten límites reales que no se pueden corregir sin migración y decisión:

- `PARTIDAS_2026` y el saldo del libro no tienen columna de ejercicio. `_consolidar` suma todos los movimientos por fecha e identificador. Un movimiento de otro año afectaría el saldo actual.
- `siguiente_folio` y el nombre de archivos usan "2026" cuando el prefolio no trae año. No usan el reloj, pero fijan un ejercicio.
- La convocatoria no guarda un ejercicio explícito; la referencia histórica está en su vigencia y en su PDF.
- Los importes publicados se conservan en el detalle de cada movimiento y en las resoluciones; no se reinterpretan.

Decisión pendiente: agregar `ejercicio` a bolsas, movimientos, resoluciones y pagos, con migración reconciliada. Corresponde a ARQ-09 y EXT-04.

### EXT-05 · Seguridad entre microservicios

| Comprobación | Resultado |
|---|---|
| Token interno en los seis procesos | Se exige `X-Interno`; ahora se compara en tiempo constante con `hmac.compare_digest`. |
| Identidad del actor | El Orquestador la deriva de la cuenta autenticada y la sobrescribe al reenviar; no copia cabeceras del navegador. |
| Sesión del Orquestador | HMAC con `compare_digest`, caducidad de 12 h y cuenta recargada de la base; el puesto no se toma del token. |
| Acceso a expedientes ajenos | `puede_ver` y `puede_bajar` por titularidad, puesto, delegación y etapa; cubierto por pruebas de 401/403/404. |
| Puertos internos | El Compose principal publica los puertos de los servicios en el host. Es una exposición de desarrollo. Los endpoints internos exigen token, pero se recomienda enlazarlos a 127.0.0.1 o retirarlos en producción. |
| Permisos PostgreSQL | Cada servicio tiene rol y base propios; `PUBLIC` sin acceso y roles cruzados revocados del base compartida. |
| Registros | Solo se registra petición, operación y estado. No se registran cuerpos, documentos, cuentas ni CLABE. |
| Llamadas directas | Un cliente con el token interno puede suplantar cabeceras de actor. El token compartido estático es la frontera actual; un modelo por servicio o mTLS queda pendiente. |

### EXT-06 · Visor Forestal

- `services/platform-api` es el esqueleto anterior: solo contiene README de módulos y no tiene proceso en Compose.
- El Visor activo es `modules/probosque/backend`, con su API `/api/v1` y sus servicios cartográficos.
- Nginx dirige `/api/tramite` al Orquestador y `/api/`, `/api/v1/forest/` y `/health` al Visor o a su interfaz.
- `git diff --name-status 08ae3c4..HEAD -- modules/probosque services/platform-api infra/nginx` está vacío: la refactorización no tocó el Visor, su configuración ni sus dependencias.
- Pruebas del Visor ejecutadas: 74 aprobadas y 5 fallidas. Las cinco fallas son de datos externos (respuesta 503 en capas Hansen/incendios), ajenas a los archivos modificados. No se declaran como regresión ni como éxito.

### EXT-07 · Incidentes históricos

| ID | Estado | Evidencia | Conclusión |
|---|---|---|---|
| H01 | Analizado, no reconciliado | La propuesta y la consulta de Finanzas usan `_consolidar`; el cierre usa un cálculo distinto | Falta reconciliación con datos reales por programa y ejercicio |
| H02 | No reproducido | `publicar_listas` desactiva la resolución previa y es idempotente si el resultado no cambia; el segundo commit del Orquestador puede fallar | Requiere el caso exacto y un mecanismo de reanudación |
| H03 | Confirmado en código | `aplicacion/cierre.py` calcula planes con `{}`; `aplicacion/pedidos.py` y `entregas.py` usan `marcas_publicadas(db)` | No se modificaron importes; falta decisión sobre la marca histórica |
| H04 | No reproducido en pruebas | La ruta de contrato de Finanzas existe y las pruebas de formalización pasan | Verificar con cuentas y sesiones reales |
| H05 | Clasificado | 33 rutas históricas sin montar: 12 Expediente, 8 Métricas, 7 Formalización, 6 Dictaminación; `platform-api` sin proceso | Retirar en ARQ-11 tras revisar consumidores |
| H06 | No reproducido | El seed cargó cinco anexos; el 422 no se repitió | Falta el archivo y el cuerpo exactos |
| H07 | Causa identificada | Unicidad global por programa en la aplicación; la base ya no la impone | Falta decidir la regla por ejercicio |

Un caso sintético aprobado no cierra ninguno de estos incidentes.

### EXT-08 · Observabilidad y recuperación

`X-Request-ID` se genera en el borde del Orquestador y se propaga a los servicios; las pruebas de traza verifican una creación y tres llamadas de una propuesta, incluidos identificadores no confiables. No se registran datos personales.

| Escenario | Estado actual | Pendiente |
|---|---|---|
| Fallo antes de escribir | La validación previa rechaza y no deja cambios; probado en publicación y presupuesto | Conservar |
| Fallo después de confirmar | La publicación escribe en Expediente y después en Convocatorias | Sin saga ni outbox; riesgo abierto |
| Respuesta perdida | Un reintento de resolución recibe 409; la lista en Convocatorias se duplicaría | Clave idempotente en los dos extremos |
| Solicitud duplicada | Bloqueos y rechazos en depósito, resolución y libro | Publicación de listas sin idempotencia |
| Eventos repetidos o desordenados | Solo existe el bus de prueba; no hay consumidores de eventos | No aplica todavía |
| Reinicio de contenedores | Las bases y archivos viven en volúmenes | Falta comprobar operaciones pendientes |
| Recuperación | No hay reanudación automática | Diseñar en ARQ-10 |

### EXT-09 · Frontend

Los contratos públicos no cambiaron (OpenAPI idéntico), por lo que no se requiere transición. `npm --prefix frontend test` pasó los cuatro ejecutores y `npm --prefix frontend run build` terminó correctamente. No se levantó el entorno aislado, así que no se probaron cuentas ni sesiones distintas ni la propagación de una modificación de Finanzas a Comité, Área Técnica, pedidos, ministraciones y cierre. Esa validación queda pendiente y no se declara aprobada.

### EXT-10 · Integración continua

El repositorio no tenía workflows de GitHub Actions. Los comandos verificados localmente son: seis suites de servicios, auditoría arquitectónica, OpenAPI, `alembic heads`, `docker compose config`, construcción de imágenes y frontend. Se agregó `.github/workflows/validacion.yml` con esos pasos; su sintaxis YAML se validó, pero no se ejecutó en un runner remoto, así que la CI no se declara aprobada.

## Decisiones de ARQ-05 a ARQ-15 y de los hallazgos funcionales

- **Sin traslado de propiedad sin migración demostrada.** Dictaminación, Formalización y Métricas ya deciden sobre sus reglas, pero los actos y documentos siguen custodiados en Expediente. No se activó un escritor nuevo porque EXT-04 exige conciliación, exportación e importación verificables y reversión.
- **Libro presupuestal.** El escritor efectivo sigue siendo Expediente. La propuesta de Formalización como destino no se ejecuta hasta incorporar el ejercicio fiscal, las liberaciones y la conciliación de saldos.
- **BUG-001.** Se cambió el comportamiento: una convocatoria no puede existir sin programa. Se justificó en la regla de la convocatoria individual y se actualizaron las pruebas. No se asigna CC por defecto.
- **BUG-002.** El catálogo oficial de SEPOMEX se descarga a `data/catalogo_postal/` y no se versiona. Sin catálogo la API responde 503 y el backend solo valida el formato; con catálogo valida existencia y congruencia. El frontend autocompleta y permite elegir colonia.
- **BUG-003.** La edad se calcula con años cumplidos. Se aplica a personas físicas identificadas; la denominación de la persona jurídica queda fuera. No se fijaron excepciones de representación legal sin fundamento.
- **BUG-004.** Ante geometrías con varios anillos se rechaza explícitamente en vez de recortar. La persistencia se probó en SQLite; la rama PostGIS conserva el SQL original y no se probó en esta sesión.
- **BUG-005.** El certificado de manejo vuelve a mostrarse como opcional y pendiente normativo. No se declara obligatorio ni condicional hasta revisar la RO.
- **ARQ-12.** `platform-api` se conserva como referencia histórica sin proceso ni consumidores. No se toca el Visor Forestal.
- **ARQ-13 y ARQ-14.** No se implementaron actores, permisos ni fórmulas sin documentos normativos acreditados.

