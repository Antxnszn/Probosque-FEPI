# Arquitectura objetivo y límites

El criterio de extracción es qué dato se necesita, quién puede decidir y quién puede confirmar la escritura. Los adaptadores FastAPI comprueban identidad, convierten cuerpos y excepciones y delegan las decisiones. SQLAlchemy, el almacenamiento de archivos y los clientes HTTP se mantienen fuera de las políticas.

| Servicio | Responsabilidad de dominio | Datos que puede escribir |
|---|---|---|
| Convocatorias | Catálogo, visibilidad, fechas, convocatoria individual, publicación, vigencia, anexos y versiones publicadas | Su propia convocatoria, programa, documentos, anexos y archivos |
| Expediente Digital | Solicitud, identidad y representación, requisitos, predio y geometría, evidencias, revisión, historial y persistencia de actos enlazados | Su agregado documental y los actos que sigan vinculados por FK. Custodia transitoria del libro presupuestal completo |
| Dictaminación | Procedencia, factibilidad, puntuación, evaluación por concepto, preferencias de lista, cambios de lugar y sesión | Ninguna escritura externa. El acto se conserva en Expediente hasta una migración reconciliada |
| Formalización y Seguimiento | Instrumento, requisitos de pago, cálculo de apoyo, ministraciones, entregas, comprobación, visitas, reintegros y futura propiedad íntegra del libro | Las políticas extraídas devuelven decisiones. El libro y casos siguen en la transacción de Expediente hasta el corte descrito en 08 |
| Métricas y Cierre | Criterios de cierre, agregación por programa e indicadores para UIPPE | Las proyecciones se calculan sin copiar padrón ni escribir en otra base |
| Orquestador | Autenticación, sesión, autorización, coordinación de rutas, contexto de operación y propagación de errores | Solo sus cuentas y avisos |

## Selección y extensión

Cada contexto conserva su propio vocabulario. La solicitud persistida aporta su programa y sus datos de modalidad, informe y dictamen. En creación y cambios de borrador se valida la propuesta contra Convocatorias. Un registro explícito conoce CC, PSA, RHF, PS y MFS. Las variantes con comportamiento idéntico pueden referir la misma política mediante entradas explícitas. No se crea una clase vacía por programa ni se infiere que un código desconocido es CC o MFS.

El ejercicio histórico se conserva cuando el origen lo especifica. Las operaciones sin ejercicio almacenado no eligen la normativa por el reloj, ni crean bolsas anuales nuevas. La arquitectura no resuelve por sí misma la falta de una versión acreditada.

## Comunicación y fallos

Los contratos internos son de evaluación sin escritura y se autentican con el token de servicio. Se transmite solo lo necesario para decidir. No se comparten sesiones, tablas, modelos ni importaciones de aplicación. El propietario valida su entrada. El consumidor valida la salida antes de confirmar un cambio. Un servicio indisponible no autoriza adoptar reglas locales diferentes. Las vistas masivas requieren evaluación por lote. El fallo de una decisión previa no puede dejar un movimiento presupuestal parcial.
