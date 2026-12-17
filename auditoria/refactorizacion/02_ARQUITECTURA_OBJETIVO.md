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

## Estructura interna aplicada en ARQ-01 a ARQ-04

Los cinco servicios de negocio comparten estas capas:

```text
microservicio/
├── app/
│   ├── main.py              # composición: monta routers, sin reglas
│   ├── api/                 # adaptadores HTTP
│   │   ├── dependencias.py  # identidad y autorización
│   │   ├── errores.py       # traducción de errores a HTTP
│   │   └── rutas/           # routers
│   ├── infraestructura/     # configuración, base de datos, modelos, clientes, archivos
│   ├── general/             # reglas generales del trámite
│   └── programas/           # políticas particulares por programa
├── alembic/
└── tests/
```

Reglas de dependencia comprobadas automáticamente:

- `general/` y `programas/` solo usan la biblioteca estándar y se importan entre sí. No dependen de FastAPI, SQLAlchemy, Redis, HTTPX, Pydantic ni de `api/`, `infraestructura/` o `aplicacion/`.
- `infraestructura/` puede usar el dominio y sus tecnologías, pero no importa `api/`.
- `api/` convierte HTTP y delega; `main.py` solo compone.
- No hay ciclos de importación ni referencias al interior de otro microservicio.
- Cada registro de programa declara explícitamente CC, PSA, RHF, PS y MFS.

Desviaciones justificadas:

- `services/expediente-digital/app/contratos/` se conserva como paquete neutral de contratos de frontera compartidos por la API y los clientes HTTP internos. Moverlo a `api/` obligaría a `infraestructura/` a depender de la capa API.
- `services/convocatorias/app/aplicacion/` existe porque sus operaciones coordinan reglas, repositorio y almacenamiento de archivos; no es una capa vacía.
- Los `negocio.py` históricos no montados permanecen en su sitio y se clasifican como código histórico hasta ARQ-11.

## Límites de la capa de aplicación

`aplicacion/` contiene los casos de uso que coordinan dominio, persistencia, clientes internos y generación documental. No importa `api/`, no depende de FastAPI y no usa `HTTPException`; expresa los rechazos con `DatoInvalido`, `Conflicto`, `NoEncontrado`, `SinPermiso` o `ArchivoDemasiadoGrande`, que `api/errores.py` traduce a 422, 409, 404, 403 y 413.

`api/rutas/` conserva los nombres de función y las firmas de los endpoints para no alterar los `operationId` ni los parámetros del OpenAPI. También conserva la autenticación, la autorización por puesto y la conversión de la respuesta.

En Expediente Digital `api/presentacion.py` concentra la serialización. `contratos/` sigue siendo la frontera compartida. En los otros cuatro servicios los contratos de la API viven en `api/contratos.py`.

## Corte efectivo tras MIG-01 y MIG-02

```text
Frontend (React/Vite)
        |
        v
Orquestador (cuentas, sesion, permisos, trazas y sagas)
   |            |              |              |              |
   v            v              v              v              v
Convocatorias  Expediente   Dictaminacion  Formalizacion  Metricas
   |            |              |              |              |
   v            v              v              v              v
 DB propia    DB propia      DB propia      DB propia      DB propia
 catalogo     solicitud      actos          reglas de      indicadores
 anexos       documentos     juridico y     pago, libro   cierre
              proyecciones   tecnico        y seguimiento
```

- El dictamen jurídico y el técnico se deciden y escriben en Dictaminación.
- Expediente custodia los documentos FO-PB-505 y técnico, y mantiene proyecciones reversibles de lectura.
- El Orquestador conserva las rutas públicas y ejecuta sagas idempotentes: contexto del custodio, acto en Dictaminación, proyección documental y confirmación.
- Las claves de operación se persisten en los receptores. Una respuesta perdida se reintenta sin duplicar actos ni documentos.
- La comunicación entre servicios usa contratos JSON internos con token compartido. El aislamiento por servicio o mTLS sigue pendiente.
- Las responsabilidades que aún no se transfirieron siguen en Expediente: resolución, contrato, pedidos, seguimiento, libro y cierre.
