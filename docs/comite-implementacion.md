# Módulo del Comité

El Comité consulta el expediente activo y registra una resolución manual. Las reglas provisionales están centralizadas en `resultados_permitidos` en `services/expediente-digital/app/comite.py`. El resultado jurídico no procedente permite únicamente no aprobada; con jurídico procedente se requiere dictamen técnico, y el resultado no factible solo permite no aprobada. Los dos favorables permiten los tres resultados. La resolución no cambia los dictámenes ni el estado de la solicitud.

## Integración

El orquestador expone, para personal con puesto `comite`, `GET /api/tramite/v1/comite/solicitudes`, `GET /api/tramite/v1/comite/solicitudes/{id}` y `POST /api/tramite/v1/comite/solicitudes/{id}/resolucion`. Este último recibe formulario multipart con `resultado`, `numero_sesion`, `acuerdo`, `fecha_resolucion`, `motivo`, `observaciones` y `archivo`. Expediente digital ofrece las mismas operaciones bajo `/interno/v1/comite`. Los documentos y shapefiles utilizan las rutas existentes. La evidencia de acuerdo solo se descarga con puesto de Comité; su metadato no se incluye en la lista general de documentos.

La migración `20261203_0014` crea `resolucion_comite` con referencias a solicitud y documento, y unicidad por solicitud y documento. El registro toma un bloqueo de fila en PostgreSQL y mantiene la restricción única como protección ante concurrencia. La evidencia se guarda en el volumen de expediente y el registro documental y la resolución se confirman en una transacción; ante errores controlados se elimina el archivo recién escrito. Una interrupción brusca del proceso entre escritura y confirmación puede dejar un archivo huérfano y requiere revisión operativa del almacenamiento.

El historial disponible muestra únicamente fechas ya registradas y la identidad y fecha del acuerdo: el sistema anterior no ofrece una bitácora completa de eventos ni fechas individuales de emisión de dictámenes. El modelo de cuenta no dispone de un campo general de área administrativa; la interfaz muestra el nombre y el puesto del Comité. No se publican resultados.

## Verificación local

La compilación del frontend pasa tras corregir los cinco errores TypeScript preexistentes. Las pruebas del visor pasan 7/7. Expediente digital pasa 15/15, incluyendo reglas, acceso, las tres resoluciones, persistencia, evidencia, duplicados, fallo de confirmación y migración en SQLite. El orquestador pasa la nueva prueba de permisos; su suite completa queda en 3 aprobadas y 1 fallo preexistente que esperaba 501 y obtiene 401. La migración se aplicó a PostgreSQL de desarrollo aislado y el flujo se probó mediante HTTP; la validación visual en navegador continúa pendiente. El detalle está en `validacion-comite-local.md`.

Se conserva la limitación anterior de seguridad: los servicios internos confían en una clave compartida y cabeceras de identidad; Compose publica puertos internos y permite una clave predeterminada de desarrollo. Las nuevas rutas no agregan exposición ni claves, pero heredan esa frontera de confianza. Revisar el aislamiento de red y la configuración de la clave antes de un despliegue.

## Migración y reversión

La migración es aditiva y se ha aplicado únicamente en una base de validación aislada. Antes de operar en otra base, verificar su estado y respaldo y ejecutar las migraciones de expediente digital con la configuración correspondiente. Su `downgrade` elimina la tabla de resoluciones: **no ejecutarlo si contiene información que deba conservarse**. Los documentos y archivos físicos del acuerdo requieren una estrategia de conservación independiente; el downgrade no los elimina.

Para revertir solo el código antes de aplicar la migración, retirar los cambios y archivos de Comité listados en el control de versiones, preservando `.gitignore` y `docs/diagnostico-comite.md`, que eran anteriores. Si ya existen resoluciones, respaldar y decidir su conservación antes de cualquier reversión de esquema o archivos; no se debe borrar información automáticamente.
