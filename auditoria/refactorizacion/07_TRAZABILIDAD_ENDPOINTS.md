# Trazabilidad de endpoints

La comparación utiliza cada método del OpenAPI generado por la aplicación y los esquemas de entrada y salida referenciados. Se conservan rutas públicas, incluidos los cinco métodos del comodín y el GET de salud fuera del prefijo. Un contrato igual solo acredita estructura. Las pruebas observadas corresponden al cuerpo del endpoint y no prueban todos los permisos o modalidades. Los casos con rechazo en dependencias pueden aparecer sin traza. Los nombres de prueba se resuelven como en [04](04_MATRIZ_RESPONSABILIDADES.md).

Las rutas del frontend son relativas a `frontend/src/features/tramite/`. Se cotejaron los helpers, parámetros de rutas y llamadas dinámicas con la línea base. El enlace del cliente con cada componente permite seguir el método en la puerta pública. Una ausencia de coincidencia no autoriza borrar una operación. El propietario indica el dominio de destino, con persistencia según [06](06_MAPA_DEPENDENCIAS.md).


## convocatorias

| Endpoint | Router anterior | Router posterior | Servicio propietario | Programas | Contrato conservado | Prueba de regresión | Consumidor en el corte inicial |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `DELETE /api/convocatorias/v1/pendiente` | main.py:37 · pendiente | — | convocatorias | — | Base | salud | Marcador 501 |
| `GET /api/convocatorias/v1/pendiente` | main.py:37 · pendiente | — | convocatorias | — | Base | salud | Marcador 501 |
| `PATCH /api/convocatorias/v1/pendiente` | main.py:37 · pendiente | — | convocatorias | — | Base | salud | Marcador 501 |
| `POST /api/convocatorias/v1/pendiente` | main.py:37 · pendiente | — | convocatorias | — | Base | salud | Marcador 501 |
| `PUT /api/convocatorias/v1/pendiente` | main.py:37 · pendiente | — | convocatorias | — | Base | salud | Marcador 501 |
| `GET /health` | main.py:26 · health | — | convocatorias | — | Base | salud | Salud de orquestador |
| `POST /interno/v1/bus/eco` | main.py:50 · eco_bus | — | convocatorias | — | Base | Sin traza | Prueba de bus de orquestador |
| `GET /interno/v1/convocatorias` | negocio.py:242 · listar | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `POST /interno/v1/convocatorias` | negocio.py:256 · crear | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `DELETE /interno/v1/convocatorias/{convocatoria_id}` | negocio.py:340 · eliminar | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `GET /interno/v1/convocatorias/{convocatoria_id}` | negocio.py:281 · detalle | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `PATCH /interno/v1/convocatorias/{convocatoria_id}` | negocio.py:286 · cambiar | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `POST /interno/v1/convocatorias/{convocatoria_id}/anexos` | negocio.py:499 · subir_anexo | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `DELETE /interno/v1/convocatorias/{convocatoria_id}/anexos/{anexo_id}` | negocio.py:533 · quitar_anexo | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `GET /interno/v1/convocatorias/{convocatoria_id}/anexos/{anexo_id}/archivo` | negocio.py:558 · bajar_anexo | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `POST /interno/v1/convocatorias/{convocatoria_id}/listas` | negocio.py:437 · guardar_listas_publicadas | — | convocatorias | Los cinco | Base | Sin traza | solicitudes_proxy.publicar_listas_convocatoria |
| `GET /interno/v1/convocatorias/{convocatoria_id}/pdf` | negocio.py:396 · bajar_pdf | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `POST /interno/v1/convocatorias/{convocatoria_id}/pdf` | negocio.py:352 · subir_pdf | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `POST /interno/v1/convocatorias/{convocatoria_id}/publicar` | negocio.py:320 · publicar | — | convocatorias | Los cinco | Base | bloque_ii | Vía puerta pública homóloga |
| `GET /interno/v1/convocatorias/{convocatoria_id}/reglas` | negocio.py:388 · bajar_reglas | — | convocatorias | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/convocatorias/{convocatoria_id}/reglas` | negocio.py:372 · subir_reglas | — | convocatorias | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/convocatorias/{convocatoria_id}/resultado` | negocio.py:404 · publicar_resultado | — | convocatorias | Los cinco | Base | bloque_ii | solicitudes_proxy.publicar_lista |
| `GET /interno/v1/programas` | negocio.py:237 · programas | — | convocatorias | Los cinco | Base | Sin traza | Vía puerta pública homóloga |

## expediente-digital

| Endpoint | Router anterior | Router posterior | Servicio propietario | Programas | Contrato conservado | Prueba de regresión | Consumidor en el corte inicial |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `DELETE /api/expediente-digital/v1/pendiente` | main.py:53 · pendiente | — | expediente-digital | — | Base | salud | Marcador 501 |
| `GET /api/expediente-digital/v1/pendiente` | main.py:53 · pendiente | — | expediente-digital | — | Base | salud | Marcador 501 |
| `PATCH /api/expediente-digital/v1/pendiente` | main.py:53 · pendiente | — | expediente-digital | — | Base | salud | Marcador 501 |
| `POST /api/expediente-digital/v1/pendiente` | main.py:53 · pendiente | — | expediente-digital | — | Base | salud | Marcador 501 |
| `PUT /api/expediente-digital/v1/pendiente` | main.py:53 · pendiente | — | expediente-digital | — | Base | salud | Marcador 501 |
| `GET /health` | main.py:42 · health | — | expediente-digital | — | Base | salud | Salud de orquestador |
| `GET /interno/v1/archivo/solicitudes` | cierre.py:516 · bandeja_archivo | — | metricas-cierre | Los cinco | Base | cierre | Vía puerta pública homóloga |
| `GET /interno/v1/archivo/solicitudes/{solicitud_id}` | cierre.py:525 · detalle_archivo | — | metricas-cierre | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/bus/eco` | main.py:66 · eco_bus | — | expediente-digital | — | Base | Sin traza | Prueba de bus de orquestador |
| `POST /interno/v1/comite/acuse` | comite.py:174 · acuse_sesion | — | dictaminacion | Los cinco | Base | comite | Vía puerta pública homóloga |
| `GET /interno/v1/comite/convocatorias/{convocatoria_id}/lista` | comite.py:241 · lista_pdf | — | dictaminacion | Los cinco | Base | comite | Vía puerta pública homóloga |
| `POST /interno/v1/comite/convocatorias/{convocatoria_id}/publicar-listas` | comite.py:376 · publicar_listas | — | dictaminacion | Los cinco | Base | Sin traza | solicitudes_proxy.publicar_listas_convocatoria |
| `GET /interno/v1/comite/reintegros` | reintegro.py:181 · bandeja_comite | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/comite/reintegros/{solicitud_id}` | reintegro.py:187 · detalle_comite | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/comite/reintegros/{solicitud_id}/acuerdo` | reintegro.py:196 · guardar_acuerdo | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/comite/solicitudes` | comite.py:218 · bandeja | — | dictaminacion | Los cinco | Base | comite | Vía puerta pública homóloga |
| `GET /interno/v1/comite/solicitudes/{solicitud_id}` | comite.py:229 · detalle | — | dictaminacion | Los cinco | Base | comite, validacion_superficie | Vía puerta pública homóloga |
| `POST /interno/v1/comite/solicitudes/{solicitud_id}/resolucion` | comite.py:551 · resolver | — | dictaminacion | Los cinco | Base | cierre, comite, entregas, formalizacion, informe, verificacion | Vía puerta pública homóloga |
| `GET /interno/v1/delegacion/pedidos` | pedidos.py:403 · bandeja_delegacion | — | formalizacion-seguimiento | Los cinco | Base | pedidos | Vía puerta pública homóloga |
| `GET /interno/v1/delegacion/pedidos/{solicitud_id}` | pedidos.py:408 · detalle_delegacion | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/delegacion/pedidos/{solicitud_id}` | pedidos.py:413 · oficio_delegacion | — | formalizacion-seguimiento | Los cinco | Base | pedidos | Vía puerta pública homóloga |
| `GET /interno/v1/delegacion/seguimiento` | seguimiento.py:67 · bandeja | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/delegacion/seguimiento/{solicitud_id}` | seguimiento.py:74 · detalle | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/delegacion/seguimiento/{solicitud_id}/archivo` | seguimiento.py:127 · guardar_formato | — | formalizacion-seguimiento | Los cinco | Base | verificacion | Vía puerta pública homóloga |
| `POST /interno/v1/delegacion/seguimiento/{solicitud_id}/visitas` | seguimiento.py:83 · guardar_visita | — | formalizacion-seguimiento | Los cinco | Base | cierre, verificacion | Vía puerta pública homóloga |
| `POST /interno/v1/delegacion/seguimiento/{solicitud_id}/visitas/{visita_id}` | seguimiento.py:99 · marcar_visita | — | formalizacion-seguimiento | Los cinco | Base | cierre | Vía puerta pública homóloga |
| `POST /interno/v1/entregas/{entrega_id}/confirmar` | entregas.py:298 · confirmar | — | formalizacion-seguimiento | Los cinco | Base | entregas | Vía puerta pública homóloga |
| `GET /interno/v1/fiduciaria/entregas` | entregas.py:282 · bandeja_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | entregas | Vía puerta pública homóloga |
| `GET /interno/v1/fiduciaria/entregas/{solicitud_id}` | entregas.py:287 · detalle_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/fiduciaria/entregas/{solicitud_id}` | entregas.py:292 · registrar_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | entregas | Vía puerta pública homóloga |
| `GET /interno/v1/fiduciaria/pedidos` | pedidos.py:450 · bandeja_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/fiduciaria/pedidos/{solicitud_id}` | pedidos.py:455 · detalle_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/fiduciaria/pedidos/{solicitud_id}` | pedidos.py:460 · aviso_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/entregas` | entregas.py:266 · bandeja_finanzas | — | formalizacion-seguimiento | Los cinco | Base | entregas, formalizacion | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/entregas/{solicitud_id}` | entregas.py:271 · detalle_finanzas | — | formalizacion-seguimiento | Los cinco | Base | entregas | Vía puerta pública homóloga |
| `POST /interno/v1/finanzas/entregas/{solicitud_id}` | entregas.py:276 · registrar_finanzas | — | formalizacion-seguimiento | Los cinco | Base | entregas | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/pagos` | formalizacion.py:79 · datos_pago | — | formalizacion-seguimiento | Los cinco | Base | formalizacion | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/pedidos` | pedidos.py:434 · bandeja_finanzas | — | formalizacion-seguimiento | Los cinco | Base | pedidos | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/pedidos/{solicitud_id}` | pedidos.py:439 · detalle_finanzas | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/finanzas/pedidos/{solicitud_id}` | pedidos.py:444 · aviso_finanzas | — | formalizacion-seguimiento | Los cinco | Base | pedidos | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/presupuesto` | presupuesto.py:265 · consultar | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/finanzas/presupuesto` | presupuesto.py:271 · registrar | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/reintegros` | reintegro.py:231 · bandeja_finanzas | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/reintegros/{solicitud_id}` | reintegro.py:237 · detalle_finanzas | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/finanzas/reintegros/{solicitud_id}/cuenta` | reintegro.py:246 · guardar_cuenta | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/finanzas/reintegros/{solicitud_id}/deposito` | reintegro.py:271 · guardar_deposito | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/solicitudes` | formalizacion.py:86 · bandeja_finanzas | — | formalizacion-seguimiento | Los cinco | Base | formalizacion | Vía puerta pública homóloga |
| `GET /interno/v1/finanzas/solicitudes/{solicitud_id}` | formalizacion.py:93 · detalle_finanzas | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/finanzas/solicitudes/{solicitud_id}/contrato` | formalizacion.py:129 · guardar_contrato | — | formalizacion-seguimiento | Los cinco | Base | cierre, entregas, formalizacion, informe, verificacion | Vía puerta pública homóloga |
| `GET /interno/v1/indicadores` | cierre.py:715 · indicadores | — | metricas-cierre | Los cinco | Base | cierre | Vía puerta pública homóloga |
| `GET /interno/v1/juridica/reintegros` | reintegro.py:303 · bandeja_juridica | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/juridica/reintegros/{solicitud_id}` | reintegro.py:309 · detalle_juridica | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/listas/solicitudes` | solicitudes.py:874 · listar_listas | — | dictaminacion | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `PUT /interno/v1/listas/solicitudes/{solicitud_id}/superficie` | solicitudes.py:885 · asignar_superficie | — | dictaminacion | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/quejas` | cierre.py:764 · listar_quejas | — | metricas-cierre | Los cinco | Base | cierre | Vía puerta pública homóloga |
| `POST /interno/v1/quejas` | cierre.py:742 · presentar_queja | — | metricas-cierre | Los cinco | Base | cierre | Vía puerta pública homóloga |
| `POST /interno/v1/quejas/{queja_id}/respuesta` | cierre.py:775 · responder_queja | — | metricas-cierre | Los cinco | Base | cierre | Vía puerta pública homóloga |
| `GET /interno/v1/seguimiento/archivo` | cierre.py:480 · bandeja_pase | — | metricas-cierre | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/seguimiento/archivo/{solicitud_id}` | cierre.py:487 · detalle_pase | — | metricas-cierre | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/seguimiento/archivo/{solicitud_id}` | cierre.py:499 · pasar_archivo | — | metricas-cierre | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/seguimiento/compromisos/{compromiso_id}` | formalizacion.py:214 · marcar_compromiso | — | formalizacion-seguimiento | Los cinco | Base | formalizacion | Vía puerta pública homóloga |
| `GET /interno/v1/seguimiento/solicitudes` | formalizacion.py:198 · bandeja_seguimiento | — | formalizacion-seguimiento | Los cinco | Base | formalizacion | Vía puerta pública homóloga |
| `GET /interno/v1/seguimiento/solicitudes/{solicitud_id}` | formalizacion.py:205 · detalle_seguimiento | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/seguimiento/solicitudes/{solicitud_id}/cierre` | cierre.py:508 · registrar_cierre | — | metricas-cierre | Los cinco | Base | cierre | Vía puerta pública homóloga |
| `POST /interno/v1/seguimiento/solicitudes/{solicitud_id}/informe` | formalizacion.py:303 · marcar_informe | — | formalizacion-seguimiento | Los cinco | Base | cierre, informe | Vía puerta pública homóloga |
| `GET /interno/v1/solicitudes` | solicitudes.py:860 · listar | — | expediente-digital | Los cinco | Base | bandejas_coordinacion_tecnica, comite, formalizacion, revision_documental | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes` | solicitudes.py:929 · crear | — | expediente-digital | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/requisitos-documentales` | solicitudes.py:913 · consultar_requisitos | — | expediente-digital | Los cinco | Base | requisitos_documentales | Vía puerta pública homóloga |
| `GET /interno/v1/solicitudes/{solicitud_id}` | solicitudes.py:1111 · detalle | — | expediente-digital | Los cinco | Base | bandejas_coordinacion_tecnica, informe, informe_visita, revision_documental, validacion_superficie, visita_tecnica | Vía puerta pública homóloga |
| `PATCH /interno/v1/solicitudes/{solicitud_id}` | solicitudes.py:1123 · cambiar | — | expediente-digital | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/archivos` | solicitudes.py:1151 · subir | — | expediente-digital | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/solicitudes/{solicitud_id}/archivos/{archivo_id}` | solicitudes.py:1265 · bajar | — | expediente-digital | Los cinco | Base | cierre, comite, formato_501, informe, informe_visita, pedidos, validacion_superficie, verificacion, visita_tecnica | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/aviso` | seguimiento.py:153 · guardar_aviso | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/comprobante` | solicitudes.py:1909 · guardar_comprobante | — | expediente-digital | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/correccion` | solicitudes.py:1951 · pedir_correccion | — | expediente-digital | Los cinco | Base | revision_documental | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/dictamen-juridico` | solicitudes.py:1527 · dictamen_juridico | — | dictaminacion | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/dictamen-tecnico` | solicitudes.py:1734 · dictamen_tecnico | — | dictaminacion | Los cinco | Base | bandejas_coordinacion_tecnica, validacion_superficie | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/enviar` | solicitudes.py:2008 · enviar | — | expediente-digital | Los cinco | Base | requisitos_documentales | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/fo-pb-501-preliminar` | solicitudes.py:1276 · generar_501_preliminar | — | expediente-digital | Los cinco | Base | formato_501 | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/informe` | formalizacion.py:271 · guardar_informe | — | formalizacion-seguimiento | Los cinco | Base | cierre, informe | Vía puerta pública homóloga |
| `GET /interno/v1/solicitudes/{solicitud_id}/informe-visita` | solicitudes.py:1598 · consultar_informe_visita | — | expediente-digital | Los cinco | Base | informe_visita | Vía puerta pública homóloga |
| `PUT /interno/v1/solicitudes/{solicitud_id}/informe-visita` | solicitudes.py:1606 · guardar_informe_visita | — | expediente-digital | Los cinco | Base | informe_visita | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/informe-visita/documentos` | solicitudes.py:1673 · documento_informe_visita | — | expediente-digital | Los cinco | Base | informe_visita | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/informe-visita/poligono` | solicitudes.py:1659 · poligono_visita | — | expediente-digital | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/informe-visita/shapefile` | solicitudes.py:1638 · shapefile_visita | — | expediente-digital | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/poligono` | solicitudes.py:1321 · poligono | — | expediente-digital | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `PUT /interno/v1/solicitudes/{solicitud_id}/revision-documental/borrador` | solicitudes.py:800 · revision_borrador | — | expediente-digital | Los cinco | Base | revision_documental | Vía puerta pública homóloga |
| `GET /interno/v1/solicitudes/{solicitud_id}/shapefile` | solicitudes.py:1298 · bajar_shapefile | — | expediente-digital | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/shapefile` | solicitudes.py:1365 · shapefile | — | expediente-digital | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `PUT /interno/v1/solicitudes/{solicitud_id}/validacion-superficie` | solicitudes.py:1706 · validar_superficie | — | expediente-digital | Los cinco | Base | informe_visita, validacion_superficie | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/validacion-superficie/calcular` | solicitudes.py:1691 · calcular_superficie | — | expediente-digital | Los cinco | Base | validacion_superficie | Vía puerta pública homóloga |
| `POST /interno/v1/solicitudes/{solicitud_id}/validacion-superficie/evidencia` | solicitudes.py:1697 · evidencia_visita | — | expediente-digital | Los cinco | Base | validacion_superficie | Vía puerta pública homóloga |
| `PUT /interno/v1/solicitudes/{solicitud_id}/visita` | solicitudes.py:1847 · programar_visita | — | expediente-digital | Los cinco | Base | bandejas_coordinacion_tecnica, visita_tecnica | Vía puerta pública homóloga |
| `GET /interno/v1/tecnica/adhesion` | formalizacion.py:505 · bandeja_adhesion | — | formalizacion-seguimiento | Los cinco | Base | formalizacion | Vía puerta pública homóloga |
| `GET /interno/v1/tecnica/adhesion/{solicitud_id}` | formalizacion.py:512 · detalle_adhesion | — | formalizacion-seguimiento | Los cinco | Base | formalizacion | Vía puerta pública homóloga |
| `POST /interno/v1/tecnica/adhesion/{solicitud_id}` | formalizacion.py:533 · guardar_adhesion | — | formalizacion-seguimiento | Los cinco | Base | formalizacion | Vía puerta pública homóloga |
| `GET /interno/v1/tecnica/pedidos` | pedidos.py:419 · bandeja_tecnica | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `GET /interno/v1/tecnica/pedidos/{solicitud_id}` | pedidos.py:424 · detalle_tecnica | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Vía puerta pública homóloga |
| `POST /interno/v1/tecnica/pedidos/{solicitud_id}/turnar` | pedidos.py:429 · turnar_tecnica | — | formalizacion-seguimiento | Los cinco | Base | pedidos | Vía puerta pública homóloga |

## dictaminacion

| Endpoint | Router anterior | Router posterior | Servicio propietario | Programas | Contrato conservado | Prueba de regresión | Consumidor en el corte inicial |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `DELETE /api/dictaminacion/v1/pendiente` | main.py:35 · pendiente | — | dictaminacion | — | Base | salud | Marcador 501 |
| `GET /api/dictaminacion/v1/pendiente` | main.py:35 · pendiente | — | dictaminacion | — | Base | salud | Marcador 501 |
| `PATCH /api/dictaminacion/v1/pendiente` | main.py:35 · pendiente | — | dictaminacion | — | Base | salud | Marcador 501 |
| `POST /api/dictaminacion/v1/pendiente` | main.py:35 · pendiente | — | dictaminacion | — | Base | salud | Marcador 501 |
| `PUT /api/dictaminacion/v1/pendiente` | main.py:35 · pendiente | — | dictaminacion | — | Base | salud | Marcador 501 |
| `GET /health` | main.py:24 · health | — | dictaminacion | — | Base | salud | Salud de orquestador |
| `POST /interno/v1/bus/eco` | main.py:48 · eco_bus | — | dictaminacion | — | Base | Sin traza | Prueba de bus de orquestador |

## formalizacion-seguimiento

| Endpoint | Router anterior | Router posterior | Servicio propietario | Programas | Contrato conservado | Prueba de regresión | Consumidor en el corte inicial |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `DELETE /api/formalizacion-seguimiento/v1/pendiente` | main.py:35 · pendiente | — | formalizacion-seguimiento | — | Base | salud | Marcador 501 |
| `GET /api/formalizacion-seguimiento/v1/pendiente` | main.py:35 · pendiente | — | formalizacion-seguimiento | — | Base | salud | Marcador 501 |
| `PATCH /api/formalizacion-seguimiento/v1/pendiente` | main.py:35 · pendiente | — | formalizacion-seguimiento | — | Base | salud | Marcador 501 |
| `POST /api/formalizacion-seguimiento/v1/pendiente` | main.py:35 · pendiente | — | formalizacion-seguimiento | — | Base | salud | Marcador 501 |
| `PUT /api/formalizacion-seguimiento/v1/pendiente` | main.py:35 · pendiente | — | formalizacion-seguimiento | — | Base | salud | Marcador 501 |
| `GET /health` | main.py:24 · health | — | formalizacion-seguimiento | — | Base | salud | Salud de orquestador |
| `POST /interno/v1/bus/eco` | main.py:48 · eco_bus | — | formalizacion-seguimiento | — | Base | Sin traza | Prueba de bus de orquestador |

## metricas-cierre

| Endpoint | Router anterior | Router posterior | Servicio propietario | Programas | Contrato conservado | Prueba de regresión | Consumidor en el corte inicial |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `DELETE /api/metricas-cierre/v1/pendiente` | main.py:35 · pendiente | — | metricas-cierre | — | Base | salud | Marcador 501 |
| `GET /api/metricas-cierre/v1/pendiente` | main.py:35 · pendiente | — | metricas-cierre | — | Base | salud | Marcador 501 |
| `PATCH /api/metricas-cierre/v1/pendiente` | main.py:35 · pendiente | — | metricas-cierre | — | Base | salud | Marcador 501 |
| `POST /api/metricas-cierre/v1/pendiente` | main.py:35 · pendiente | — | metricas-cierre | — | Base | salud | Marcador 501 |
| `PUT /api/metricas-cierre/v1/pendiente` | main.py:35 · pendiente | — | metricas-cierre | — | Base | salud | Marcador 501 |
| `GET /health` | main.py:24 · health | — | metricas-cierre | — | Base | salud | Salud de orquestador |
| `POST /interno/v1/bus/eco` | main.py:48 · eco_bus | — | metricas-cierre | — | Base | Sin traza | Prueba de bus de orquestador |

## orquestador

| Endpoint | Router anterior | Router posterior | Servicio propietario | Programas | Contrato conservado | Prueba de regresión | Consumidor en el corte inicial |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `GET /api/tramite/v1/archivo/solicitudes` | solicitudes_proxy.py:540 · bandeja_archivo | — | metricas-cierre | Los cinco | Base | Sin traza | Cierre.tsx:147 |
| `GET /api/tramite/v1/archivo/solicitudes/{solicitud_id}` | solicitudes_proxy.py:546 · detalle_archivo | — | metricas-cierre | Los cinco | Base | Sin traza | Cierre.tsx:175 |
| `GET /api/tramite/v1/arranque` | tramite.py:114 · arranque | — | orquestador | — | Base | cuentas_bloque_i | PuertaCuentas.tsx:39 |
| `POST /api/tramite/v1/bus/prueba` | main.py:124 · prueba_bus | — | orquestador | — | Base | Sin traza | ../gestion/GestionEstructuraPage.tsx:76 |
| `POST /api/tramite/v1/comite/acuse` | solicitudes_proxy.py:204 · acuse_comite | — | dictaminacion | Los cinco | Base | Sin traza | ListasVista.tsx:740 |
| `GET /api/tramite/v1/comite/convocatorias/{convocatoria_id}/lista` | solicitudes_proxy.py:210 · lista_comite | — | dictaminacion | Los cinco | Base | Sin traza | Sin llamada identificada |
| `POST /api/tramite/v1/comite/convocatorias/{convocatoria_id}/listas` | solicitudes_proxy.py:216 · publicar_listas_convocatoria | — | dictaminacion | Los cinco | Base | Sin traza | ListasVista.tsx:1239 |
| `POST /api/tramite/v1/comite/convocatorias/{convocatoria_id}/publicar` | solicitudes_proxy.py:256 · publicar_lista | — | dictaminacion | Los cinco | Base | Sin traza | Sin llamada identificada |
| `GET /api/tramite/v1/comite/reintegros` | solicitudes_proxy.py:421 · bandeja_reintegros | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Reintegro.tsx:42–44, 74 |
| `GET /api/tramite/v1/comite/reintegros/{solicitud_id}` | solicitudes_proxy.py:427 · detalle_reintegro | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Reintegro.tsx:42–44, 107 |
| `POST /api/tramite/v1/comite/reintegros/{solicitud_id}/acuerdo` | solicitudes_proxy.py:433 · acuerdo_reintegro | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Reintegro.tsx:42–44, 115 |
| `GET /api/tramite/v1/comite/solicitudes` | solicitudes_proxy.py:178 · bandeja_comite | — | dictaminacion | Los cinco | Base | comite | Comite.tsx:36 |
| `GET /api/tramite/v1/comite/solicitudes/{solicitud_id}` | solicitudes_proxy.py:184 · detalle_comite | — | dictaminacion | Los cinco | Base | comite | Comite.tsx:63 |
| `POST /api/tramite/v1/comite/solicitudes/{solicitud_id}/resolucion` | solicitudes_proxy.py:190 · resolver_comite | — | dictaminacion | Los cinco | Base | comite, cuentas_bloque_i | Comite.tsx:72 |
| `GET /api/tramite/v1/convocatorias` | convocatorias_proxy.py:162 · listar | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:223, Convocatorias.tsx:273, Convocatorias.tsx:284, Convocatorias.tsx:411, ListasVista.tsx:1088, PuertaCuentas.tsx:438, Solicitudes.tsx:603, Solicitudes.tsx:704 |
| `POST /api/tramite/v1/convocatorias` | convocatorias_proxy.py:167 · crear | — | convocatorias | Los cinco | Base | cuentas_bloque_i | Convocatorias.tsx:481 |
| `DELETE /api/tramite/v1/convocatorias/{convocatoria_id}` | convocatorias_proxy.py:190 · eliminar | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:512 |
| `GET /api/tramite/v1/convocatorias/{convocatoria_id}` | convocatorias_proxy.py:173 · detalle | — | convocatorias | Los cinco | Base | Sin traza | Comite.tsx:65, Convocatorias.tsx:332, Convocatorias.tsx:418, Solicitudes.tsx:901, Solicitudes.tsx:906 |
| `PATCH /api/tramite/v1/convocatorias/{convocatoria_id}` | convocatorias_proxy.py:178 · cambiar | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:480 |
| `POST /api/tramite/v1/convocatorias/{convocatoria_id}/anexos` | convocatorias_proxy.py:236 · subir_anexo | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:467 |
| `DELETE /api/tramite/v1/convocatorias/{convocatoria_id}/anexos/{anexo_id}` | convocatorias_proxy.py:260 · quitar_anexo | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:501 |
| `GET /api/tramite/v1/convocatorias/{convocatoria_id}/anexos/{anexo_id}/archivo` | convocatorias_proxy.py:266 · bajar_anexo | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:114, Convocatorias.tsx:141, Convocatorias.tsx:377 |
| `GET /api/tramite/v1/convocatorias/{convocatoria_id}/pdf` | convocatorias_proxy.py:231 · bajar_pdf | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:362, Convocatorias.tsx:574 |
| `POST /api/tramite/v1/convocatorias/{convocatoria_id}/pdf` | convocatorias_proxy.py:196 · subir_pdf | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:451 |
| `POST /api/tramite/v1/convocatorias/{convocatoria_id}/publicar` | convocatorias_proxy.py:184 · publicar | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:283, Convocatorias.tsx:485 |
| `GET /api/tramite/v1/convocatorias/{convocatoria_id}/reglas` | convocatorias_proxy.py:226 · bajar_reglas | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:368, Convocatorias.tsx:587 |
| `POST /api/tramite/v1/convocatorias/{convocatoria_id}/reglas` | convocatorias_proxy.py:211 · subir_reglas | — | convocatorias | Los cinco | Base | Sin traza | Convocatorias.tsx:457 |
| `GET /api/tramite/v1/cuentas` | tramite.py:185 · listar_personal | — | orquestador | — | Base | Sin traza | PuertaCuentas.tsx:297 |
| `POST /api/tramite/v1/cuentas` | tramite.py:194 · crear_personal | — | orquestador | — | Base | cuentas_bloque_i | Pantallas.tsx:478 |
| `POST /api/tramite/v1/cuentas/solicitante` | tramite.py:129 · alta_solicitante | — | orquestador | — | Base | cuentas_bloque_i | PuertaCuentas.tsx:121–123 |
| `POST /api/tramite/v1/cuentas/super-admin` | tramite.py:146 · alta_super_admin | — | orquestador | — | Base | cuentas_bloque_i | PuertaCuentas.tsx:116 |
| `PATCH /api/tramite/v1/cuentas/{cuenta_id}` | tramite.py:215 · cambiar_personal | — | orquestador | — | Base | cuentas_bloque_i | PuertaCuentas.tsx:310 |
| `GET /api/tramite/v1/delegacion/pedidos` | solicitudes_proxy.py:577 · bandeja_pedidos_delegacion | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:94–114 |
| `GET /api/tramite/v1/delegacion/pedidos/{solicitud_id}` | solicitudes_proxy.py:583 · detalle_pedido_delegacion | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:178 |
| `POST /api/tramite/v1/delegacion/pedidos/{solicitud_id}` | solicitudes_proxy.py:589 · oficio_pedido_delegacion | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:186 |
| `GET /api/tramite/v1/delegacion/seguimiento` | solicitudes_proxy.py:366 · bandeja_periodo | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Seguimiento.tsx:97 |
| `GET /api/tramite/v1/delegacion/seguimiento/{solicitud_id}` | solicitudes_proxy.py:372 · detalle_periodo | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Seguimiento.tsx:122 |
| `POST /api/tramite/v1/delegacion/seguimiento/{solicitud_id}/archivo` | solicitudes_proxy.py:410 · guardar_formato | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Seguimiento.tsx:322 |
| `POST /api/tramite/v1/delegacion/seguimiento/{solicitud_id}/visitas` | solicitudes_proxy.py:378 · guardar_visita | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Seguimiento.tsx:185 |
| `POST /api/tramite/v1/delegacion/seguimiento/{solicitud_id}/visitas/{visita_id}` | solicitudes_proxy.py:391 · marcar_visita | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Seguimiento.tsx:257 |
| `GET /api/tramite/v1/delegaciones` | tramite.py:119 · delegaciones | — | orquestador | — | Base | Sin traza | Pantallas.tsx:469, PuertaCuentas.tsx:304 |
| `POST /api/tramite/v1/entregas/{entrega_id}/confirmar` | solicitudes_proxy.py:707 · confirmar_entrega | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pantallas.tsx:256 |
| `GET /api/tramite/v1/fecha-operacion` | main.py:88 · leer_fecha_operacion | — | orquestador | — | Base | salud | Sin llamada identificada |
| `GET /api/tramite/v1/fiduciaria/entregas` | solicitudes_proxy.py:680 · bandeja_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Sin llamada hallada, interfaz de pedidos |
| `GET /api/tramite/v1/fiduciaria/entregas/{solicitud_id}` | solicitudes_proxy.py:686 · detalle_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Sin llamada hallada, interfaz de pedidos |
| `POST /api/tramite/v1/fiduciaria/entregas/{solicitud_id}` | solicitudes_proxy.py:692 · registrar_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Sin llamada hallada, interfaz de pedidos |
| `GET /api/tramite/v1/fiduciaria/pedidos` | solicitudes_proxy.py:634 · bandeja_pedidos_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:94–114 |
| `GET /api/tramite/v1/fiduciaria/pedidos/{solicitud_id}` | solicitudes_proxy.py:640 · detalle_pedido_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:178 |
| `POST /api/tramite/v1/fiduciaria/pedidos/{solicitud_id}` | solicitudes_proxy.py:646 · aviso_pedido_fiduciaria | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:186 |
| `GET /api/tramite/v1/finanzas/entregas` | solicitudes_proxy.py:661 · bandeja_entregas | — | formalizacion-seguimiento | Los cinco | Base | cuentas_bloque_i | Sin llamada hallada, interfaz de pedidos |
| `GET /api/tramite/v1/finanzas/entregas/{solicitud_id}` | solicitudes_proxy.py:667 · detalle_entrega | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Sin llamada hallada, interfaz de pedidos |
| `POST /api/tramite/v1/finanzas/entregas/{solicitud_id}` | solicitudes_proxy.py:673 · registrar_entrega | — | formalizacion-seguimiento | Los cinco | Base | cuentas_bloque_i | Sin llamada hallada, interfaz de pedidos |
| `GET /api/tramite/v1/finanzas/pagos` | solicitudes_proxy.py:310 · datos_pago | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Formalizacion.tsx:79 |
| `GET /api/tramite/v1/finanzas/pedidos` | solicitudes_proxy.py:615 · bandeja_pedidos_finanzas | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:94–114 |
| `GET /api/tramite/v1/finanzas/pedidos/{solicitud_id}` | solicitudes_proxy.py:621 · detalle_pedido_finanzas | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:178 |
| `POST /api/tramite/v1/finanzas/pedidos/{solicitud_id}` | solicitudes_proxy.py:627 · aviso_pedido_finanzas | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:186 |
| `GET /api/tramite/v1/finanzas/presupuesto` | solicitudes_proxy.py:270 · consultar_presupuesto | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Presupuesto.tsx:65 |
| `POST /api/tramite/v1/finanzas/presupuesto` | solicitudes_proxy.py:276 · registrar_presupuesto | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Presupuesto.tsx:87 |
| `GET /api/tramite/v1/finanzas/reintegros` | solicitudes_proxy.py:445 · bandeja_dinero | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Reintegro.tsx:42–44, 74 |
| `GET /api/tramite/v1/finanzas/reintegros/{solicitud_id}` | solicitudes_proxy.py:451 · detalle_dinero | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Reintegro.tsx:42–44, 107 |
| `POST /api/tramite/v1/finanzas/reintegros/{solicitud_id}/cuenta` | solicitudes_proxy.py:457 · cuenta_reintegro | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Reintegro.tsx:42–44, 128 |
| `POST /api/tramite/v1/finanzas/reintegros/{solicitud_id}/deposito` | solicitudes_proxy.py:469 · deposito_reintegro | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Reintegro.tsx:42–44, 139 |
| `GET /api/tramite/v1/finanzas/solicitudes` | solicitudes_proxy.py:316 · bandeja_finanzas | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Formalizacion.tsx:49,106 |
| `GET /api/tramite/v1/finanzas/solicitudes/{solicitud_id}` | solicitudes_proxy.py:322 · detalle_finanzas | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Formalizacion.tsx:118 |
| `POST /api/tramite/v1/finanzas/solicitudes/{solicitud_id}/contrato` | solicitudes_proxy.py:328 · guardar_contrato | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Formalizacion.tsx:138 |
| `GET /api/tramite/v1/indicadores` | solicitudes_proxy.py:552 · indicadores | — | metricas-cierre | Los cinco | Base | Sin traza | Cierre.tsx:235 |
| `GET /api/tramite/v1/juridica/reintegros` | solicitudes_proxy.py:475 · bandeja_juridica | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Reintegro.tsx:42–44, 74 |
| `GET /api/tramite/v1/juridica/reintegros/{solicitud_id}` | solicitudes_proxy.py:481 · detalle_juridica | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Reintegro.tsx:42–44, 107 |
| `GET /api/tramite/v1/listas/solicitudes` | solicitudes_proxy.py:166 · listar_listas | — | dictaminacion | Los cinco | Base | Sin traza | ListasVista.tsx:902, ListasVista.tsx:1074 |
| `PUT /api/tramite/v1/listas/solicitudes/{solicitud_id}/superficie` | solicitudes_proxy.py:172 · asignar_superficie | — | dictaminacion | Los cinco | Base | Sin traza | ListasVista.tsx:950 |
| `GET /api/tramite/v1/programas` | convocatorias_proxy.py:157 · programas | — | convocatorias | Los cinco | Base | Sin traza | Sin llamada identificada |
| `GET /api/tramite/v1/puestos` | tramite.py:124 · puestos | — | orquestador | — | Base | Sin traza | Sin llamada identificada |
| `GET /api/tramite/v1/quejas` | solicitudes_proxy.py:564 · listar_quejas | — | metricas-cierre | Los cinco | Base | Sin traza | Cierre.tsx:305, Pantallas.tsx:397, Pantallas.tsx:416 |
| `POST /api/tramite/v1/quejas` | solicitudes_proxy.py:558 · presentar_queja | — | metricas-cierre | Los cinco | Base | Sin traza | Pantallas.tsx:415 |
| `POST /api/tramite/v1/quejas/{queja_id}/respuesta` | solicitudes_proxy.py:571 · responder_queja | — | metricas-cierre | Los cinco | Base | Sin traza | Cierre.tsx:319 |
| `GET /api/tramite/v1/salud` | main.py:93 · salud_servicios | — | orquestador | — | Base | Sin traza | ../gestion/GestionEstructuraPage.tsx:47 |
| `GET /api/tramite/v1/seguimiento/archivo` | solicitudes_proxy.py:522 · bandeja_pase | — | metricas-cierre | Los cinco | Base | Sin traza | Cierre.tsx:64 |
| `GET /api/tramite/v1/seguimiento/archivo/{solicitud_id}` | solicitudes_proxy.py:528 · detalle_pase | — | metricas-cierre | Los cinco | Base | Sin traza | Cierre.tsx:92 |
| `POST /api/tramite/v1/seguimiento/archivo/{solicitud_id}` | solicitudes_proxy.py:534 · pasar_archivo | — | metricas-cierre | Los cinco | Base | Sin traza | Cierre.tsx:99 |
| `POST /api/tramite/v1/seguimiento/compromisos/{compromiso_id}` | solicitudes_proxy.py:355 · marcar_compromiso | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Sin llamada identificada |
| `GET /api/tramite/v1/seguimiento/solicitudes` | solicitudes_proxy.py:343 · bandeja_seguimiento | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Seguimiento.tsx:365 |
| `GET /api/tramite/v1/seguimiento/solicitudes/{solicitud_id}` | solicitudes_proxy.py:349 · detalle_seguimiento | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Seguimiento.tsx:391 |
| `POST /api/tramite/v1/seguimiento/solicitudes/{solicitud_id}/cierre` | solicitudes_proxy.py:516 · registrar_cierre | — | metricas-cierre | Los cinco | Base | Sin traza | Sin llamada identificada |
| `POST /api/tramite/v1/seguimiento/solicitudes/{solicitud_id}/informe` | solicitudes_proxy.py:504 · marcar_informe | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Seguimiento.tsx:402 |
| `POST /api/tramite/v1/sesion` | tramite.py:166 · ingresar | — | orquestador | — | Base | cuentas_bloque_i | PuertaCuentas.tsx:121–123 |
| `GET /api/tramite/v1/solicitudes` | solicitudes_proxy.py:72 · listar | — | expediente-digital | Los cinco | Base | Sin traza | Pantallas.tsx:99, Pantallas.tsx:283, Pantallas.tsx:392, PuertaCuentas.tsx:272, PuertaCuentas.tsx:396, Solicitudes.tsx:602 |
| `POST /api/tramite/v1/solicitudes` | solicitudes_proxy.py:77 · crear | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:1085 |
| `POST /api/tramite/v1/solicitudes/requisitos-documentales` | solicitudes_proxy.py:84 · requisitos_documentales | — | expediente-digital | Los cinco | Base | requisitos_documentales | Solicitudes.tsx:995 |
| `GET /api/tramite/v1/solicitudes/{solicitud_id}` | solicitudes_proxy.py:93 · detalle | — | expediente-digital | Los cinco | Base | Sin traza | InformeVisita.tsx:51, InformeVisita.tsx:64, Solicitudes.tsx:899, VisitaTecnica.tsx:19 |
| `PATCH /api/tramite/v1/solicitudes/{solicitud_id}` | solicitudes_proxy.py:713 · cambiar | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:1085 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/archivos` | solicitudes_proxy.py:725 · subir | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:2574 |
| `GET /api/tramite/v1/solicitudes/{solicitud_id}/archivos/{archivo_id}` | solicitudes_proxy.py:749 · bajar | — | expediente-digital | Los cinco | Base | Sin traza | Adhesion.tsx:141, Adhesion.tsx:157, Cierre.tsx:55, Comite.tsx:80, Formalizacion.tsx:29, Formalizacion.tsx:97, Formalizacion.tsx:153, Formalizacion.tsx:161, InformeVisita.tsx:109, InformeVisita.tsx:109, InformeVisita.tsx:110, InformeVisita.tsx:110, Pantallas.tsx:126, Pantallas.tsx:127, Pantallas.tsx:144, Pantallas.tsx:153, Pantallas.tsx:163, Pantallas.tsx:174, Pantallas.tsx:176, Pantallas.tsx:197, Pantallas.tsx:266, Pantallas.tsx:303, Pantallas.tsx:324, Pantallas.tsx:335, Pantallas.tsx:345, Pedidos.tsx:165, Seguimiento.tsx:206, Seguimiento.tsx:337, Seguimiento.tsx:354, Seguimiento.tsx:426, Seguimiento.tsx:430, Seguimiento.tsx:559, Seguimiento.tsx:578, Seguimiento.tsx:582, Solicitudes.tsx:1762, Solicitudes.tsx:1842, Solicitudes.tsx:2238, Solicitudes.tsx:2239, Solicitudes.tsx:2303, Solicitudes.tsx:2305, Solicitudes.tsx:2326, Solicitudes.tsx:2369, Solicitudes.tsx:2469, Solicitudes.tsx:2538, VisitaTecnica.tsx:55 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/aviso` | solicitudes_proxy.py:487 · guardar_aviso | — | expediente-digital | Los cinco | Base | Sin traza | Seguimiento.tsx:492 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/comprobante` | solicitudes_proxy.py:838 · comprobante | — | expediente-digital | Los cinco | Base | cuentas_bloque_i | Solicitudes.tsx:1893 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/correccion` | solicitudes_proxy.py:861 · correccion | — | expediente-digital | Los cinco | Base | cuentas_bloque_i | Solicitudes.tsx:1919, Solicitudes.tsx:2166 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/dictamen-juridico` | solicitudes_proxy.py:786 · dictamen_juridico | — | dictaminacion | Los cinco | Base | cuentas_bloque_i | Solicitudes.tsx:1826 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/dictamen-tecnico` | solicitudes_proxy.py:808 · dictamen_tecnico | — | dictaminacion | Los cinco | Base | Sin traza | Solicitudes.tsx:1747 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/enviar` | solicitudes_proxy.py:872 · enviar | — | expediente-digital | Los cinco | Base | requisitos_documentales | Solicitudes.tsx:1110 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/fo-pb-501-preliminar` | solicitudes_proxy.py:720 · generar_501_preliminar | — | expediente-digital | Los cinco | Base | Sin traza | Sin llamada identificada |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/informe` | solicitudes_proxy.py:493 · guardar_informe | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Seguimiento.tsx:519 |
| `GET /api/tramite/v1/solicitudes/{solicitud_id}/informe-visita` | solicitudes_proxy.py:111 · consultar_informe_visita | — | expediente-digital | Los cinco | Base | Sin traza | InformeVisita.tsx:51 |
| `PUT /api/tramite/v1/solicitudes/{solicitud_id}/informe-visita` | solicitudes_proxy.py:117 · guardar_informe_visita | — | expediente-digital | Los cinco | Base | Sin traza | InformeVisita.tsx:56 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/informe-visita/documentos` | solicitudes_proxy.py:123 · documento_informe_visita | — | expediente-digital | Los cinco | Base | Sin traza | InformeVisita.tsx:70 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/informe-visita/poligono` | solicitudes_proxy.py:147 · poligono_visita | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:2119 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/informe-visita/shapefile` | solicitudes_proxy.py:130 · shapefile_visita | — | expediente-digital | Los cinco | Base | Sin traza | InformeVisita.tsx:63, Solicitudes.tsx:2117 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/poligono` | solicitudes_proxy.py:754 · poligono | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:1104 |
| `PUT /api/tramite/v1/solicitudes/{solicitud_id}/revision-documental/borrador` | solicitudes_proxy.py:802 · revision_documental_borrador | — | expediente-digital | Los cinco | Base | revision_documental | Solicitudes.tsx:975 |
| `GET /api/tramite/v1/solicitudes/{solicitud_id}/shapefile` | solicitudes_proxy.py:760 · bajar_shapefile | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:2281, Solicitudes.tsx:2289, Solicitudes.tsx:2446 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/shapefile` | solicitudes_proxy.py:765 · shapefile | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:1099 |
| `PUT /api/tramite/v1/solicitudes/{solicitud_id}/validacion-superficie` | solicitudes_proxy.py:98 · validar_superficie | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:2122 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/validacion-superficie/calcular` | solicitudes_proxy.py:153 · calcular_superficie | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:2081 |
| `POST /api/tramite/v1/solicitudes/{solicitud_id}/validacion-superficie/evidencia` | solicitudes_proxy.py:159 · evidencia_visita | — | expediente-digital | Los cinco | Base | Sin traza | Solicitudes.tsx:2133 |
| `PUT /api/tramite/v1/solicitudes/{solicitud_id}/visita` | solicitudes_proxy.py:104 · programar_visita | — | expediente-digital | Los cinco | Base | visita_tecnica | VisitaTecnica.tsx:27 |
| `GET /api/tramite/v1/tecnica/adhesion` | solicitudes_proxy.py:282 · bandeja_adhesion | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Adhesion.tsx:77 |
| `GET /api/tramite/v1/tecnica/adhesion/{solicitud_id}` | solicitudes_proxy.py:288 · detalle_adhesion | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Adhesion.tsx:109 |
| `POST /api/tramite/v1/tecnica/adhesion/{solicitud_id}` | solicitudes_proxy.py:294 · guardar_adhesion | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Adhesion.tsx:117 |
| `GET /api/tramite/v1/tecnica/pedidos` | solicitudes_proxy.py:597 · bandeja_pedidos_tecnica | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:94–114 |
| `GET /api/tramite/v1/tecnica/pedidos/{solicitud_id}` | solicitudes_proxy.py:603 · detalle_pedido_tecnica | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:178 |
| `POST /api/tramite/v1/tecnica/pedidos/{solicitud_id}/turnar` | solicitudes_proxy.py:609 · turnar_pedido_tecnica | — | formalizacion-seguimiento | Los cinco | Base | Sin traza | Pedidos.tsx:186 |
| `GET /api/tramite/v1/yo` | tramite.py:180 · yo | — | orquestador | — | Base | Sin traza | Sin llamada identificada |
| `DELETE /api/tramite/v1/{resto}` | main.py:162 · pendiente | — | orquestador | — | Base | Sin traza | No aplica, comodín 501/405 |
| `GET /api/tramite/v1/{resto}` | main.py:162 · pendiente | — | orquestador | — | Base | Sin traza | No aplica, comodín 501/405 |
| `PATCH /api/tramite/v1/{resto}` | main.py:162 · pendiente | — | orquestador | — | Base | Sin traza | No aplica, comodín 501/405 |
| `POST /api/tramite/v1/{resto}` | main.py:162 · pendiente | — | orquestador | — | Base | Sin traza | No aplica, comodín 501/405 |
| `PUT /api/tramite/v1/{resto}` | main.py:162 · pendiente | — | orquestador | — | Base | Sin traza | No aplica, comodín 501/405 |
| `GET /health` | main.py:83 · health | — | orquestador | — | Base | salud | Sin llamada identificada |

## Declaraciones no montadas

La aplicación inicial no las ofrece. Se cotejaron módulos, método, ruta y función para distinguirlas de sus homónimas activas. Ninguna se habilita mediante el montaje de `negocio.py`.

| Servicio | Método y ruta | Declaración | Razón para conservar sin activar |
| --- | --- | --- | --- |
| expediente-digital | GET /interno/v1/solicitudes | services/expediente-digital/app/negocio.py:146 listar | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | GET /interno/v1/conteos | services/expediente-digital/app/negocio.py:154 conteos | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | POST /interno/v1/solicitudes | services/expediente-digital/app/negocio.py:165 crear | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | GET /interno/v1/solicitudes/{solicitud_id} | services/expediente-digital/app/negocio.py:186 detalle | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | PATCH /interno/v1/solicitudes/{solicitud_id} | services/expediente-digital/app/negocio.py:193 cambiar | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | POST /interno/v1/solicitudes/{solicitud_id}/estado | services/expediente-digital/app/negocio.py:215 cambiar_estado | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | POST /interno/v1/solicitudes/{solicitud_id}/documentos | services/expediente-digital/app/negocio.py:249 subir_documento | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | POST /interno/v1/solicitudes/{solicitud_id}/poligono | services/expediente-digital/app/negocio.py:272 guardar_poligono | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | POST /interno/v1/solicitudes/{solicitud_id}/shapefile | services/expediente-digital/app/negocio.py:292 subir_shapefile | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | POST /interno/v1/archivos | services/expediente-digital/app/negocio.py:318 subir_archivo | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | GET /interno/v1/archivos/{archivo_id} | services/expediente-digital/app/negocio.py:340 bajar_archivo | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| expediente-digital | GET /interno/v1/documentos/{documento_id} | services/expediente-digital/app/negocio.py:350 bajar_documento | Modelo de flujo anterior, convive con solicitudes y archivos activos |
| dictaminacion | GET /interno/v1/solicitudes/{solicitud_id}/dictamen | services/dictaminacion/app/negocio.py:68 leer | Otros DTO y tablas de dictamen y resolución |
| dictaminacion | POST /interno/v1/dictamenes-juridicos | services/dictaminacion/app/negocio.py:84 guardar_juridico | Otros DTO y tablas de dictamen y resolución |
| dictaminacion | POST /interno/v1/dictamenes-tecnicos | services/dictaminacion/app/negocio.py:100 guardar_tecnico | Otros DTO y tablas de dictamen y resolución |
| dictaminacion | POST /interno/v1/resoluciones | services/dictaminacion/app/negocio.py:116 resolver | Otros DTO y tablas de dictamen y resolución |
| dictaminacion | GET /interno/v1/lista-espera | services/dictaminacion/app/negocio.py:144 lista | Otros DTO y tablas de dictamen y resolución |
| dictaminacion | GET /interno/v1/conteos | services/dictaminacion/app/negocio.py:151 conteos | Otros DTO y tablas de dictamen y resolución |
| formalizacion-seguimiento | GET /interno/v1/solicitudes/{solicitud_id}/formalizacion | services/formalizacion-seguimiento/app/negocio.py:87 leer | Otros DTO y tablas de contrato, ministración y seguimiento |
| formalizacion-seguimiento | POST /interno/v1/contratos | services/formalizacion-seguimiento/app/negocio.py:107 guardar_contrato | Otros DTO y tablas de contrato, ministración y seguimiento |
| formalizacion-seguimiento | POST /interno/v1/ministraciones | services/formalizacion-seguimiento/app/negocio.py:122 guardar_ministracion | Otros DTO y tablas de contrato, ministración y seguimiento |
| formalizacion-seguimiento | GET /interno/v1/ministraciones | services/formalizacion-seguimiento/app/negocio.py:142 listar_ministraciones | Otros DTO y tablas de contrato, ministración y seguimiento |
| formalizacion-seguimiento | POST /interno/v1/seguimientos | services/formalizacion-seguimiento/app/negocio.py:154 guardar_seguimiento | Otros DTO y tablas de contrato, ministración y seguimiento |
| formalizacion-seguimiento | POST /interno/v1/informes | services/formalizacion-seguimiento/app/negocio.py:169 guardar_informe | Otros DTO y tablas de contrato, ministración y seguimiento |
| formalizacion-seguimiento | POST /interno/v1/informes/{solicitud_id}/aprobar | services/formalizacion-seguimiento/app/negocio.py:186 aprobar_informe | Otros DTO y tablas de contrato, ministración y seguimiento |
| metricas-cierre | POST /interno/v1/cierres | services/metricas-cierre/app/negocio.py:64 cerrar | Esquema de queja y cierre ajeno al del expediente |
| metricas-cierre | GET /interno/v1/cierres | services/metricas-cierre/app/negocio.py:94 listar_cierres | Esquema de queja y cierre ajeno al del expediente |
| metricas-cierre | GET /interno/v1/archivos | services/metricas-cierre/app/negocio.py:100 listar_archivos | Esquema de queja y cierre ajeno al del expediente |
| metricas-cierre | GET /interno/v1/solicitudes/{solicitud_id}/cierre | services/metricas-cierre/app/negocio.py:110 leer | Esquema de queja y cierre ajeno al del expediente |
| metricas-cierre | GET /interno/v1/conteos | services/metricas-cierre/app/negocio.py:126 conteos | Esquema de queja y cierre ajeno al del expediente |
| metricas-cierre | POST /interno/v1/quejas | services/metricas-cierre/app/negocio.py:139 crear_queja | Esquema de queja y cierre ajeno al del expediente |
| metricas-cierre | GET /interno/v1/quejas | services/metricas-cierre/app/negocio.py:151 listar_quejas | Esquema de queja y cierre ajeno al del expediente |
| metricas-cierre | POST /interno/v1/quejas/{queja_id}/atencion | services/metricas-cierre/app/negocio.py:157 atender | Esquema de queja y cierre ajeno al del expediente |

## Reubicación de routers sin cambio de rutas

Los routers activos se movieron a `app/api/rutas/` en los cinco servicios. En Expediente Digital: `solicitudes`, `comite`, `formalizacion`, `entregas`, `pedidos`, `seguimiento`, `cierre`, `presupuesto` y `reintegro`. En Convocatorias el router activo quedó en `api/rutas/convocatorias.py`. En Dictaminación, Formalización y Métricas el router de evaluación quedó en `api/rutas/evaluacion.py`.

Las rutas, métodos, parámetros, permisos y esquemas no cambiaron. Se comparó el OpenAPI generado antes y después con `PYTHONHASHSEED=0`: idéntico en los cinco servicios. Los `negocio.py` históricos no montados de Dictaminación, Formalización, Métricas y Expediente se conservan sin activar y sus operaciones siguen fuera del contrato público.

## Consolidación de routers

Los nueve routers de Expediente Digital quedaron con funciones de endpoint, dependencias de identidad y proyecciones de respuesta. La coordinación se trasladó a `aplicacion/`. Se conservaron los nombres de función y las firmas para que los `operationId`, parámetros y modelos del OpenAPI no cambien. La comparación final volvió a coincidir en los cinco servicios.

Los cuatro `negocio.py` históricos siguen importables, sin consumidores ni montaje. Convocatorias ya no tiene el suyo porque era el único activo y se dividió por responsabilidades.
