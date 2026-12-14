# Automatizaciones locales de PROBOSQUE-FEPI

Ejecuta los comandos desde este directorio `scripts`. Las pruebas actuales corresponden a Capturando Carbono (CC) en la instancia local.

## Flujo completo

```bash
uv run flujo_integral.py
```

El menú permite elegir una o varias áreas. Siempre se respeta el orden: convocatoria, solicitante, Delegación Regional, Área Técnica, Comité, contrato, seguimiento, gestión documental y UIPPE. Si una prueba se cancela o queda bloqueada, el ejecutor continúa con la siguiente área seleccionada y registra el resultado. Si no hay expediente del flujo, el área buscará un expediente ficticio local compatible y lo indicará; para elegir uno concreto usa `--solicitud-id`.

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
| Crear las cinco cuentas CC | `uv run -m areas.administracion_usuarios --solo-cc` |

El acceso directo anterior `uv run seed_test_solicitantes.py` se conserva por compatibilidad. Para preparar marcas de corrección en vez de recepción simulada usa `uv run -m areas.delegacion_regional --revision correccion`.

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
