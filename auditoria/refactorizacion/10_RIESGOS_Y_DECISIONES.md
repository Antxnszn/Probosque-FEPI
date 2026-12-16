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
