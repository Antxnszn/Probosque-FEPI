# Automatizaciones locales de PROBOSQUE-FEPI

Ejecuta los comandos desde este directorio `scripts` y exclusivamente contra la instancia local. La administración de cuentas cubre cinco programas; el flujo integral todavía se centra en Capturando Carbono (CC).

## Flujo completo

```bash
uv run flujo_integral.py
```

El menú permite elegir una o varias áreas. Siempre se respeta el orden: convocatoria, solicitante, Delegación Regional, Área Técnica, Comité, contrato, seguimiento, gestión documental, UIPPE, Fiduciaria y Órgano de Control. Si una prueba se cancela o queda bloqueada, el ejecutor continúa con la siguiente área seleccionada y registra el resultado. Si no hay expediente del flujo, el área buscará un expediente ficticio local compatible y lo indicará; para elegir uno concreto usa `--solicitud-id`.

```bash
uv run flujo_integral.py --etapas 3,4 --solicitud-id 1
```

La recepción de Delegación se llena automáticamente y puede guardarse después de confirmarla en el navegador. Las marcas de aprobación son simuladas y no acreditan documentos reales. Área Técnica requiere dictamen jurídico procedente. Cada envío de solicitud requiere una decisión y confirmación en el navegador.

## Áreas

| Responsabilidad | Comando |
|---|---|
| Crear o revisar convocatoria | `uv run -m areas.convocatorias` |
| Registrar solicitud | `uv run -m areas.solicitante` |
| Recepción y visita de Delegación Regional | `uv run -m areas.delegacion_regional` |
| Dictamen de Área Técnica | `uv run -m areas.area_tecnica` |
| Resolución de Comité | `uv run -m areas.comite` |
| Contrato de Administración y Finanzas | `uv run -m areas.contrato` |
| Seguimiento | `uv run -m areas.seguimiento` |
| Gestión Documental | `uv run -m areas.gestion_documental` |
| UIPPE: indicadores y expedientes | `uv run -m areas.uippe` |
| Fiduciaria: aviso de entrega PSA | `uv run -m areas.fiduciaria` |
| Órgano de Control: respuesta a queja | `uv run -m areas.organo_control` |
| Administrar cuentas ficticias | `uv run python -m areas.administracion_usuarios --listar` |

El acceso directo anterior `uv run seed_test_solicitantes.py` se conserva por compatibilidad. Para preparar marcas de corrección en vez de recepción simulada usa `uv run -m areas.delegacion_regional --revision correccion`.

Fiduciaria solo recibe contratos formalizados de PSA en la implementación local; no corresponde a un expediente CC. Órgano de Control busca quejas pendientes de cualquier programa cuyo predio y texto identifiquen la prueba. Ambas áreas llenan datos ficticios, permiten revisarlos y solicitan escribir `GUARDAR` antes de registrar. Si no existe un expediente o queja elegible, informan `BLOCKED` sin crear uno. Se puede usar `--id` para limitar la búsqueda a una solicitud concreta. La infraestructura compartida permite extender las áreas a otros programas; eso no implica que todo el flujo ya esté implementado para todos ellos.

## Administración de usuarios ficticios

El catálogo define cinco cuentas base para cada programa `CC`, `PSA`, `RHF`, `PS` y `MFS`: propietario, poseedor, otro, sociedad y núcleo agrario. El perfil forma parte del catálogo y del correo de prueba; la verificación de la cuenta comprueba la clase `solicitante`, su actividad y los atributos institucionales esperados. No demuestra por sí sola que el perfil ya esté capturado en una solicitud.

| Comando | Propósito |
|---|---|
| `uv run python -m areas.administracion_usuarios --todos` | Crea o reutiliza las 25 cuentas base de los cinco programas. |
| `uv run python -m areas.administracion_usuarios --programa CC` | Crea o reutiliza las cinco cuentas base del programa indicado; también acepta `PSA`, `RHF`, `PS` y `MFS`. |
| `uv run python -m areas.administracion_usuarios --programa CC --tipo propietario --nuevo` | Crea una cuenta adicional para el programa y perfil indicados. Requiere que las cinco cuentas base del programa estén activas. |
| `uv run python -m areas.administracion_usuarios --listar` | Consulta el catálogo registrado y su actividad sin crear cuentas. |

Para `--tipo` se admiten `propietario`, `poseedor`, `otro`, `sociedad` y `nucleo_agrario`. `--programa`, `--todos`, `--listar` y `--solo-cc` son opciones excluyentes; `--nuevo` requiere `--programa` y `--tipo`. `--solo-cc` conserva la compatibilidad con la creación de las cinco cuentas CC. Sin estas opciones, el comando también prepara cuentas de personal y puede requerir la cuenta de arranque de superadministración.

Los comandos de creación usan Chromium visible y la interfaz de la instancia local. Las cuentas existentes compatibles se reutilizan; una cuenta inactiva, de clase o atributos incompatibles se marca como conflicto sin modificarla. Las cuentas adicionales usan el siguiente consecutivo disponible para ese programa y perfil, por ejemplo `cc.propietario.001@example.test`; se consideran también correos inactivos. Antes de registrar se vuelve a consultar el correo y, si otro proceso ya lo ocupó, se detiene el intento. Ante una respuesta incierta se consulta la base y no se repite automáticamente la creación.

La contraseña se obtiene de `CC_TEST_PASSWORD`, después de `FEPI_SOLICITANTE_PASSWORD` o, si no hay variables, del Llavero de macOS para el servicio `Probosque-FEPI.local.solicitantes`. Se requiere una contraseña de al menos ocho caracteres. Configura el secreto en el entorno o Llavero sin incluir su valor en archivos del repositorio, comandos compartidos ni evidencias. `--listar` no necesita la contraseña.

### Validación funcional del 14 de diciembre de 2026

Resultado reportado de creación y reutilización: **PASS** para la administración de cuentas. Se reportaron 15 cuentas base creadas y verificadas, 10 base preexistentes reutilizadas y cero conflictos; además se creó `cc.propietario.001@example.test`. Estos conteos históricos proceden del resultado proporcionado para esa ejecución y no se reconstruyen mediante el listado actual.

| Programa | Cuentas base activas | Adicionales activos |
|---|---:|---:|
| CC | 5/5 | 1 |
| PSA | 5/5 | 0 |
| RHF | 5/5 | 0 |
| PS | 5/5 | 0 |
| MFS | 5/5 | 0 |
| Total | 25/25 | 1 |

La consulta de solo lectura `--listar`, ejecutada el 14 de diciembre de 2026, confirmó los 26 solicitantes ficticios activos identificados por el catálogo, incluida la cuenta adicional. La consulta no vuelve a ejecutar la creación ni prueba el inicio de sesión o el flujo integral de esas cuentas. La compatibilidad integral de los cinco programas permanece pendiente de validación.

### Trazabilidad técnica

| Archivo o dependencia | Responsabilidad y validación |
|---|---|
| `areas/administracion_usuarios.py` | Punto de entrada que invoca `main()` del administrador. |
| `cc_automation/areas/usuarios.py` | Procesa argumentos; consulta cuentas, detecta conflictos, usa la interfaz para crear y reconsulta la persistencia. |
| `cc_automation/comun/cuentas_programa.py` | Define programas, perfiles y datos `CuentaPrograma`; identifica correos y calcula consecutivos. |
| `cc_automation/comun/credenciales.py` | Obtiene la contraseña desde variables de entorno o Llavero, sin fijarla en el código. |
| Playwright y Chromium | Operan los formularios visibles de creación en `http://localhost:8080`. |
| Docker Compose, `psql` y PostgreSQL | Consultan en modo lectura `correo`, `clase`, `puesto`, `delegacion` y `activo` de `cuenta`; confirman persistencia y detectan duplicados. No verifican contraseñas. |
| `uv` | Ejecuta el punto de entrada con el entorno Python del proyecto. |

## Organización

- `areas/`: puntos de entrada agrupados por responsabilidad.
- `cc_automation/areas/`: implementación interna de cada área.
- `cc_automation/comun/`: credenciales, cuentas, datos ficticios, geometría y componentes compartidos.
- `cc_automation/orquestador.py`: selección y ejecución secuencial de las áreas.
- `documentos/`: convocatoria, reglas y Gaceta originales disponibles.
- `evidencias/CC/`: capturas, archivos sintéticos y resultados JSON de ejecuciones.
- `herramientas/`: utilidades anteriores y entradas de compatibilidad.
- `.venv/`: entorno Python existente, administrado con `uv`.

La utilidad heredada `herramientas/recibir_predios_cc.py` opera mediante API y su opción `--aplicar` cambia expedientes; no forma parte del flujo visual ni debe emplearse cuando la prueba esté limitada a la interfaz gráfica.

## Corrección en curso: BUG-PSA-002

El informe independiente convertía todos los arreglos a texto al cargar, incluidos los objetos de `tramos`. La captura y la validación del servicio utilizan esos objetos en CC, PSA, RHF y PS; MFS utiliza mediciones escalares. Se ajustó el informe para conservar la estructura y mostrar las mediciones por tramo, además de los campos de cuenca, afectaciones y agua de PSA. El historial muestra los objetos como valores legibles.

La prueba de regresión del frontend comprueba la conservación de estructuras de los cuatro programas y las claves PSA. Las 19 pruebas existentes del servicio de informes pasaron. Sigue pendiente verificar desde la interfaz el ciclo completo de edición, guardado, recarga y finalización con datos de prueba, incluidos documentos e historial; por ello el defecto no se considera cerrado. No se ha reproducido el posible HTTP 422 original mediante una ejecución de interfaz.
