# Reglas de negocio a conservar

Las fuentes se refieren a `67201f3`. Si no se indica servicio, el archivo pertenece a `services/expediente-digital/app`. PSAHEM utiliza la clave de intercambio PSA. Los valores son comportamiento de software en el corte. Ninguna prueba con datos ficticios acredita fundamento normativo.

| ID | Clasificación | Fuente de la regla | Comportamiento que debe conservarse | Dominio |
|---|---|---|---|---|
| C01 | GENERAL | convocatorias/negocio.py:145–200,321–338 | Inicio y fin inclusivos, borrador, un programa y requisitos de publicación | Convocatorias |
| C02 | GENERAL | convocatorias/negocio.py:437–531 | Material ligado al programa, listas vigentes y versiones anteriores | Convocatorias |
| E01 | GENERAL | requisitos_documentales.py:6–58 | Identidad por CURP y nombre, papeles, representación y domicilio. Se conserva el orden de acreditación | Expediente |
| E02 | CC | requisitos_documentales.py:61–89, superficie.py:41 | Tenencia, 501/502 generados, registro pendiente y rango comprobado 1–200 ha | Expediente |
| E03 | PSAHEM | solicitudes.py:1990–2007, superficie.py:20–34 | Año de convenio de cuatro dígitos, estatal y CONAFOR frente al predio, superficie estatal declarada | Expediente |
| E04 | RHF | requisitos_documentales.py:59–84, superficie.py:43–49, informe_visita.py:220–239 | Antecedente declarado, proyecto obligatorio en modalidad uno y pendiente en dos, predio de 0.5 y polígono de 0.25 en sus controles existentes | Expediente |
| E05 | PS | superficie.py:24–33, solicitudes.py:465–491 | Navidad exclusiva, combinaciones no comparables y excepción de CLABE. La comparación y la excepción financiera usan datos distintos | Expediente |
| E06 | MFS | requisitos_documentales.py:90–95, solicitudes.py:1619–1624,1854 | FSC, revisión de gabinete, sin superficie comparable y sin cita obligatoria | Expediente |
| E07 | GENERAL | solicitudes.py:973–1024,2010–2051 | Catálogos, normalización de datos, refrendos, envío y requisitos de personas | Expediente |
| E08 | GENERAL | informe_visita.py:25–304 | Campos y tramos explícitos por programa, inventario CC y PS, croquis RHF. Distinguir borrador de finalización | Expediente |
| D01 | GENERAL | solicitudes.py:1527–1579,1733–1838 | Marcas, orden jurídico y técnico, topes declarados y comprobados y justificación de exclusiones | Dictaminación |
| D02 | PSAHEM | solicitudes.py:1775–1779, comite.py:95,134–139 | Puntuación entera de 0 a 100, quórum por reglamento. No acredita aval de comisión | Dictaminación |
| D03 | MFS | solicitudes.py:1775–1779, comite.py:91,418 | Mismo rango de gabinete, otros asientos y audiencia para reasignación | Dictaminación |
| D04 | RHF | solicitudes.py:1780–1797, comite.py:83,418 | Factibilidad por modalidad, Bosques de Agua o preservación. Reasignación con audiencia | Dictaminación |
| D05 | CC | comite.py:79–82 y ListasVista.tsx:149–162 | Asientos de carbono y preferencia observada en la propuesta | Dictaminación |
| D06 | PS | comite.py:87–90 y ListasVista.tsx:244–260 | Asientos de plantaciones y prioridad con preparación de terreno | Dictaminación |
| D07 | GENERAL | comite.py:35–43,332–530 | Resultados permitidos, cambio de lugar, acuerdo, dictamen y publicación con transacción local | Dictaminación y Expediente |
| F01 | CC | entregas.py:63–68,163–169 | Cuota con tope y corte de cinco hectáreas para 100 o 70 por ciento | Formalización |
| F02 | PSAHEM | entregas.py:69–83,170–171, pedidos.py:68 | Cuenca dominante estricta, certificado, cheque y fiduciaria | Formalización |
| F03 | RHF | entregas.py:84–91,172–173, formalizacion.py:364–371 | Prorrateo por superficie, ajuste de proyecto y planta fuera de la ministración | Formalización |
| F04 | PS | entregas.py:92–101,174–175 | Comercial y mantenimiento, tratamiento del concepto III | Formalización |
| F05 | MFS | entregas.py:105–141,176–185 | Estudios y certificaciones, importes discretos y caso mixto sin porcentaje único | Formalización |
| F06 | GENERAL | pedidos.py:74–94, reintegro.py:29–41,130–178 | Orden de oficio, informe, incumplimiento y proporcionalidad. Un aviso no acredita pago | Formalización |
| P01 | GENERAL | presupuesto.py:15–27,102–128,158–189,198–310 | Bolsa inicial de referencia, aportes, recortes, listas por incremento y reintegros. No hay reglas completas de reserva o liberación | Libro de Expediente |
| P02 | PSAHEM | reintegro.py:66–71,216–229,288 | Fideicomiso y permisos de fiduciaria | Libro de Expediente |
| M01 | CC | cierre.py:579–600,668–674, metricas_visita.py | Último inventario, perfiles alométricos y distinción sin muestreo o sin ecuación | Métricas |
| M02 | PSAHEM | cierre.py:601–621,675–680, metricas_visita.py | Lectura de cuenca, lluvia, infiltración y pendiente | Métricas |
| M03 | RHF | cierre.py:622–637,681–687 | Sumas de plantas y obras vistas, distinguiendo cero de ausencia | Métricas |
| M04 | PS | cierre.py:638–662,688–694 | Especies, conteos y superficie reconvertida | Métricas |
| M05 | MFS | cierre.py:695–701 | Estudios aprobados y cadena de custodia | Métricas |
| M06 | GENERAL | cierre.py:45–70,715–743 | Paquete, segunda ministración, reintegro, resoluciones, padrón y montos avisados | Métricas |

## Ubicación después de la extracción

- C01–C02 se implementan en `convocatorias/app/general/{publicacion,listas}.py` y `programas/__init__.py`. Los valores de partida siguen el catálogo existente.
- E01–E08 utilizan `expediente-digital/app/general/{postulacion,requisitos,superficie,geometria,visita}.py`, los adaptadores de requisitos y la selección en `programas/{postulacion,visita,periodo}.py`. Cada uno referencia las políticas de las cinco claves.
- El padrón cuantitativo y los criterios de pase residen en `metricas-cierre/app/general/{indicadores,cierre}.py`. Los cálculos se seleccionan en `programas/indicadores.py` y se implementan en `programas/*/indicadores.py`. CC conserva coeficientes y alias originales. PSA conserva el orden de lecturas y la lámina. RHF distingue conteo cero y ausente. PS suma por especie y MFS cuenta aprobaciones y cadena de custodia.

- `formalizacion-seguimiento/app/general/ministraciones.py` resuelve la precedencia del monto publicado, redondeo, proporcionalidad y apertura de segunda orden. Las cinco reglas de importe y porcentaje viven en `programas/*/ministraciones.py`. CC conserva el corte de cinco hectáreas, PSA la dominancia estricta de cuenca, RHF y PS la escala y MFS los tramos y el corte indeterminado en combinaciones.
- `general/adhesion.py` y `programas/*/adhesion.py` de Formalización concentran plazos, nota, instrumento y validación de compromisos. `general/seguimiento.py` determina cumplimiento, proporción y propuesta de reintegro. La clasificación de medios, acceso a comprobantes y carga bancaria corresponden al custodio documental.

- `dictaminacion/app/general/{dictamen,comite,listas}.py` resuelve D01–D07 en las operaciones de revisión, dictamen, asignación, publicación y sesión. `programas/*/dictamen.py` declara criterio y gabinete. `programas/*/comite.py` declara integración, reglamento y audiencia. La generación final de PDF y el archivo de resoluciones siguen junto a la transacción de Expediente.

## Reubicación tras ARQ-01 a ARQ-04

- E01–E08 conservan sus políticas. Las piezas generales que estaban en la raíz de Expediente se ubican ahora en `app/general/{requisitos_documentales,informe_visita,superficie_solicitud}.py`. Las reglas de visibilidad y de descarga por puesto están en `app/general/acceso.py` y `app/general/acceso_documentos.py`.
- C01–C02 siguen en `convocatorias/app/general/` y la selección en `app/programas/`. La coordinación de sus operaciones está en `convocatorias/app/aplicacion/convocatorias.py` y la persistencia en `app/infraestructura/repositorio.py`.
- D02–D06, F01–F05, M01–M05 y P02 permanecen en sus políticas por programa. Los routers de evaluación no contienen cálculos normativos; convierten HTTP y delegan.
- No se agregaron, eliminaron ni modificaron reglas, montos, porcentajes o criterios normativos en esta continuación.

## Clasificación final del código activo

- **Reglas generales:** `general/` de cada servicio, incluidas las de acceso, adhesión, cierre documental, resumen del expediente, banco, requisitos y revisión.
- **Reglas particulares:** `programas/` de cada servicio. Los registros declaran siempre CC, PSA, RHF, PS y MFS; una prueba arquitectónica lo verifica.
- **Casos de uso y coordinación transaccional:** `aplicacion/` de Expediente y Convocatorias. No deciden normativa nueva; ordenan reglas, persistencia, archivos y clientes internos.
- **API:** `api/` de cada servicio. Contiene routers, dependencias de identidad, contratos y proyecciones; no contiene cálculos normativos ni ramas por programa.
- **Infraestructura:** `infraestructura/` de cada servicio. Contiene configuración, base de datos, modelos, repositorios, clientes HTTP, almacenamiento y generación documental.
- **Código histórico:** los cuatro `negocio.py` no montados. No se trasladan ni se activan; quedan para ARQ-11.

Convocatorias tuvo cinco `negocio.py` al inicio. El suyo era el único montado y se dividió en API, aplicación, dominio y repositorio; los otros cuatro siguen sin montar.
