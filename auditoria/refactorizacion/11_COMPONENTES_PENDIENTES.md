# Componentes particulares pendientes

## A-07 · Comisión de Verificación Técnica de PSAHEM

El origen ya registra `puntuacion` en el gabinete de la solicitud y valida el rango 0–100. La vista de listas usa una puntuación guardada o estima prioridades desde la visita. El acuse del comité PSA requiere una marca de reglamento. Ninguna de estas tres acciones acredita verificación por la comisión.

La futura política pertenece a `services/dictaminacion/app/programas/psa/`. Podrá consumir el resultado técnico por versión y referenciar evidencias custodiadas en Expediente. Faltan autoridad e integrantes, reglas para aval o rechazo, historial de irregularidades y supervisión de recursos. No se habilitan rutas de aval ni se convierte el quórum en verificación.

## A-12 · Viveros y control de planta de RHF

Hay factibilidad por concepto, croquis de restauración, registro de plantas y obras vistas, ajuste del proyecto cuando disminuye la superficie y distinción de especie frente al reintegro monetario. Los conteos de campo no constituyen disponibilidad de vivero. El concepto III de PS también exige distinguir especie y dinero.

El requerimiento técnico se originará en `services/dictaminacion/app/programas/rhf/`. La futura operación corresponde a `services/formalizacion-seguimiento/app/programas/rhf/`. Se necesitará un contrato versionado por expediente y concepto para cantidad, especie y unidad acreditadas. Están pendientes inventario, reservas, vales, entrega, vencimiento, liberación y reposición. No hay nuevo microservicio ni saldos de vivero simulados.

## Estado posterior

- **A-07, implementado.** La Comisión de Verificación Técnica de PSAHEM se implementó con base en los artículos 31 a 34 del Reglamento Interno del Comité Técnico del FIPASAHEM (reforma de 14 de octubre de 2022), verificados con el texto publicado. La integración, las funciones y la ausencia de quórum o votación normados están registradas en `general/comision.py` y en la prueba del acto. Se agregaron la pantalla del área técnica y el reenvío del Orquestador.
- **A-12, bloqueado.** Las Reglas de Operación RHF 2026 no pudieron leerse: la URL oficial responde con el Web Application Firewall. Persisten los conteos de campo y la factibilidad, pero no se implementan inventario, reservas, vales ni vencimientos sin el texto acreditado.
