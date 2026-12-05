# Validación local del Comité

Fecha: 2026-12-03. La validación se ejecutó en el proyecto Compose aislado `fepi_comite_validacion`, usando los volúmenes propios del proyecto. No se borraron volúmenes ni datos existentes de `probosque`.

## Infraestructura y migración

Antes de migrar se comprobó que la base aislada de expediente solo tenía `spatial_ref_sys`. Se aplicó `alembic upgrade head` a esa base: PostgreSQL informó revisión `20261203_0014`, claves foráneas a solicitud y documento, y restricciones únicas de solicitud y documento. El frontend, orquestador, expediente, convocatorias, PostgreSQL, Redis, backend del visor y almacenamiento documental iniciaron correctamente. La API de trámite se probó a través del proxy del frontend.

## Recorrido integrado

Se crearon cuentas y siete expedientes de prueba exclusivamente en la base aislada. Por HTTP se verificaron autenticación, publicación de una convocatoria, registro y envío de solicitudes, documento, polígono y shapefile, recepción, dictámenes jurídico y técnico, bandeja y consulta de expediente. Se comprobaron los cinco escenarios de dictámenes, tres tipos de resolución, protección frente a usuarios sin sesión y puestos no autorizados, descarga de evidencia y rechazo de duplicados.

Cinco resoluciones y sus archivos se recuperaron tras reiniciar frontend, orquestador y expediente. Dos intentos simultáneos sobre una solicitud retornaron 201 y 409. También se guardó y recuperó íntegramente un PDF completo generado por el propio expediente. Una prueba automatizada adicional simula fallo de confirmación de la base y comprueba la reversión y eliminación del archivo recién escrito.

Los resultados anteriores son pruebas HTTP y de servicios; no se pudo realizar la inspección visual ni el recorrido mediante controles de navegador porque el host del navegador de la sesión no estaba disponible. Por tanto, la distribución visual, el mapa interactivo y los controles en navegador quedan pendientes de aceptación manual.

## Regresión

- Expediente digital: 15 pruebas aprobadas, incluida una nueva prueba del error de persistencia.
- Orquestador: 3 aprobadas y 1 fallo anterior (`test_negocio_pendiente`: esperaba 501 y recibe 401).
- Convocatorias, dictaminación, formalización y métricas: 2 aprobadas en cada servicio; son pruebas de salud, no de negocio integral.
- Backend del visor: 69 aprobadas y los mismos 5 fallos de la línea base con la base predeterminada en el puerto 5432 indisponible. La API de metadatos del visor respondió por el proxy del frontend; no se validó su mapa con datos forestales reales.
- Satelital: 6 aprobadas. Frontend: 7 pruebas del visor aprobadas y compilación correcta, con advertencias de recursos y tamaño del paquete.

## Limitaciones

- La clave interna compartida y las cabeceras de identidad mantienen la vulnerabilidad de confianza documentada en `diagnostico-comite.md`. Los puertos del entorno aislado se limitaron a `127.0.0.1`; las credenciales y configuración de desarrollo no son apropiadas para despliegue.
- La verificación del PDF de la resolución comprueba extensión y cabecera, no la estructura completa del documento. Un archivo corrupto con esa cabecera puede aceptarse.
- La escritura de archivo y el commit SQL no son atómicos entre sí. Una interrupción brusca puede dejar un archivo huérfano; en caso de fallo controlado de commit se comprobó su limpieza.
- El historial muestra solo las fechas almacenadas por el sistema y no representa una bitácora completa. El modelo de cuenta no tiene un campo general de área administrativa.

## Uso manual

Con una instalación local de desarrollo y una cuenta de personal con puesto Comité, abrir `http://localhost:8080/tramite` e iniciar sesión. Desde Inicio abrir **Bandeja**, consultar un expediente y su resolución; en **Resultados** se muestran las tres clasificaciones. Para probar un registro hay que crear una solicitud y completar los dictámenes aplicables.

Desde la raíz del repositorio se puede iniciar la configuración habitual con:

```sh
docker compose -f infra/docker-compose.yml up -d --build
```

La configuración habitual utiliza los volúmenes existentes de `probosque` y los servicios aplican migraciones al arrancar; verificar previamente la base y su respaldo antes de usarla. No ejecutar `down -v` ni un downgrade sobre datos que deban conservarse.
