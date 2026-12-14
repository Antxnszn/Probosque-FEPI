# Local PROBOSQUE-FEPI automation

Run commands from this `scripts` directory and only against the local instance. Account administration covers five programs; the end-to-end workflow currently focuses on Capturando Carbono (CC).

## Complete workflow

```bash
uv run flujo_integral.py
```

The interactive menu allows a program, an application, and one or more stages to be selected. `--etapas` sets the initial queue; each stage is reviewed through the menu. After a blocked or cancelled stage, the runner keeps that stage selected so it can be retried or another stage or program can be chosen. Use `--solicitud-id` to select an existing fictional application. The runner verifies whether each module declares support for the selected program before launching it.

The current stage order is: calls for applications, applicant, regional delegation intake, visit and report consultation, manual legal review, technical area, committee, contract, follow-up, document management, UIPPE, fiduciary, and control body.

```bash
uv run flujo_integral.py --etapas 3,4 --solicitud-id 1
```

Regional delegation intake is filled automatically and can be saved after confirmation in the browser. Approval marks are simulated and do not validate real documents. The technical area requires an eligible legal assessment. Every application submission requires a decision and confirmation in the browser.

## Areas

| Responsibility | Command |
|---|---|
| Create or review a call for applications | `uv run -m areas.convocatorias` |
| Register an application | `uv run -m areas.solicitante` |
| Regional delegation intake and visit | `uv run -m areas.delegacion_regional` |
| Legal unit manual review | `uv run -m areas.unidad_juridica --help` |
| Technical assessment | `uv run -m areas.area_tecnica` |
| Committee resolution | `uv run -m areas.comite` |
| Administration and finance contract | `uv run -m areas.contrato` |
| Follow-up | `uv run -m areas.seguimiento` |
| Document management | `uv run -m areas.gestion_documental` |
| UIPPE: indicators and records | `uv run -m areas.uippe` |
| Fiduciary: PSA delivery notice | `uv run -m areas.fiduciaria` |
| Control body: complaint response | `uv run -m areas.organo_control` |
| Manage fictional accounts | `uv run python -m areas.administracion_usuarios --listar` |

The previous entry point `uv run seed_test_solicitantes.py` remains available for compatibility. To prepare correction marks instead of simulated intake, use `uv run -m areas.delegacion_regional --revision correccion`.

In the local implementation, the fiduciary only receives formalized PSA contracts; it does not process CC applications. The control body looks for pending complaints from any program whose property and text identify them as tests. Both areas fill fictional data, allow review, and require `GUARDAR` before recording. If no eligible application or complaint exists, they report `BLOCKED` without creating one. Use `--id` to limit the search to a specific application. Shared infrastructure allows the areas to be extended to other programs; this does not mean the complete workflow is implemented for every program.

## Fictional user administration

The catalog defines five base accounts for each program, `CC`, `PSA`, `RHF`, `PS`, and `MFS`: owner, possessor, other, company, and agrarian community. The profile is part of the catalog and test email; account verification checks the `solicitante` class, active status, and expected institutional attributes. It does not by itself demonstrate that the profile has been entered in an application.

| Command | Purpose |
|---|---|
| `uv run python -m areas.administracion_usuarios --todos` | Create or reuse the 25 base accounts across the five programs. |
| `uv run python -m areas.administracion_usuarios --programa CC` | Create or reuse the five base accounts for the selected program; `PSA`, `RHF`, `PS`, and `MFS` are also supported. |
| `uv run python -m areas.administracion_usuarios --programa CC --tipo propietario --nuevo` | Create one additional account for the selected program and profile. The program's five base accounts must be active. |
| `uv run python -m areas.administracion_usuarios --listar` | Query registered accounts and active status without creating accounts. |

The accepted `--tipo` values are `propietario`, `poseedor`, `otro`, `sociedad`, and `nucleo_agrario`. The `--programa`, `--todos`, `--listar`, and `--solo-cc` options are mutually exclusive; `--nuevo` requires `--programa` and `--tipo`. The `--solo-cc` option preserves compatibility with creation of the five CC accounts. Without these options, the command also prepares staff accounts and may require the bootstrap super-administrator account.

Creation commands use visible Chromium and the local instance's interface. Compatible existing accounts are reused; inactive accounts or accounts with an incompatible class or attributes are flagged as conflicts without modification. Additional accounts use the next available sequence number for the program and profile, for example `cc.propietario.001@example.test`; inactive emails are also considered. The email is checked again before registration, and the attempt stops if another process has claimed it. After an uncertain response, the database is queried and creation is not automatically retried.

The password is read from `CC_TEST_PASSWORD`, then `FEPI_SOLICITANTE_PASSWORD`, or, if neither variable is set, from the macOS Keychain service `Probosque-FEPI.local.solicitantes`. It must contain at least eight characters. Configure the secret in the environment or Keychain without including its value in repository files, shared commands, or evidence. The `--listar` option does not require the password.

### Functional validation on December 14, 2026

Reported creation and reuse result: **PASS** for account administration. The reported run created and verified 15 base accounts, reused 10 existing base accounts, and found zero conflicts; it also created `cc.propietario.001@example.test`. These historical counts come from the reported run and cannot be reconstructed from the current listing.

| Program | Active base accounts | Active additional accounts |
|---|---:|---:|
| CC | 5/5 | 1 |
| PSA | 5/5 | 0 |
| RHF | 5/5 | 0 |
| PS | 5/5 | 0 |
| MFS | 5/5 | 0 |
| Total | 25/25 | 1 |

The read-only `--listar` query, run on December 14, 2026, confirmed the 26 active fictional applicants identified by the catalog, including the additional account. The query does not rerun account creation or test login or the complete workflow for those accounts. End-to-end compatibility across all five programs remains to be validated.

### Technical traceability

| File or dependency | Responsibility and validation |
|---|---|
| `areas/administracion_usuarios.py` | Entry point that invokes the account manager's `main()`. |
| `cc_automation/areas/usuarios.py` | Processes arguments; queries accounts, detects conflicts, creates accounts through the interface, and rechecks persistence. |
| `cc_automation/comun/cuentas_programa.py` | Defines programs, profiles, and `CuentaPrograma` data; identifies emails and calculates sequence numbers. |
| `cc_automation/comun/credenciales.py` | Reads the password from environment variables or Keychain without hard-coding it. |
| Playwright and Chromium | Operate the visible creation forms at `http://localhost:8080`. |
| Docker Compose, `psql`, and PostgreSQL | Read `correo`, `clase`, `puesto`, `delegacion`, and `activo` from `cuenta` to confirm persistence and detect duplicates. They do not verify passwords. |
| `uv` | Runs the entry point using the project's Python environment. |

## Organization

- `areas/`: entry points grouped by responsibility.
- `cc_automation/areas/`: internal implementation for each area.
- `cc_automation/comun/`: credentials, accounts, fictional data, geometry, and shared components.
- `cc_automation/orquestador.py`: selection and sequential execution of areas.
- `documentos/`: available original calls for applications, rules, and official gazette.
- `evidencias/CC/`: screenshots, synthetic files, and JSON execution results.
- `herramientas/`: legacy utilities and compatibility entry points.
- `.venv/`: existing Python environment managed with `uv`.

The legacy `herramientas/recibir_predios_cc.py` utility uses the API, and its `--aplicar` option changes applications; it is not part of the visual workflow and must not be used when testing is restricted to the graphical interface.

## Correction in progress: BUG-PSA-002

The independent visit report converted every array to text on load, including `tramos` objects. The visit form and service validation use those objects for CC, PSA, RHF, and PS; MFS uses scalar measurements. The report was adjusted to preserve the structure and display measurements by section, as well as PSA watershed, damage, and water fields. History displays objects as readable values.

The frontend regression test checks preservation of the structures for the four programs and PSA keys. All 19 existing report service tests passed. The complete edit, save, reload, and finalization cycle, including documents and history, still needs to be verified through the interface with test data; therefore the defect is not considered closed. The potential original HTTP 422 has not been reproduced through the interface.
