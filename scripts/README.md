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

## Multiprogram audit and validation status

The matrix describes the current implementation, not a completed end-to-end run. `NOT_TESTED` means that code or a manual path exists but its full functional flow has not been validated in this work. `BLOCKED` means that the requested automated path is missing or lacks verified prerequisites. `NO_APLICA` is used only where the current system excludes the program. A historical result does not establish a new end-to-end pass.

| Stage | CC | PSA | RHF | PS | MFS | Evidence or limitation |
|---|---|---|---|---|---|---|
| 1. User administration | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | Five-account catalog and additional-account generation exist; historical account verification is recorded above. |
| 2. Calls for applications | NOT_TESTED | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | Automation and local official PDFs are configured for CC and PSA only. |
| 3. Applicant | NOT_TESTED | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | Automated scenarios currently support CC and PSA only. |
| 4. Delegation intake | NOT_TESTED | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | CC and PSA paths exist; other programs require implementation and validation. |
| 5. Technical visit | NOT_TESTED | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | Current delegation automation is restricted to CC and PSA. |
| 6. Visit report | NOT_TESTED | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | Current standalone stage is consultation; editing and finalization remain pending. |
| 7. Legal unit | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | Manual-review entry point accepts five programs; workflow and evidence remain to be verified. |
| 8. Technical area | NOT_TESTED | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | Automation accepts CC and PSA; PSA requires an explicit application ID. |
| 9. Committee | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | BLOCKED | Automation selects CC records only. |
| 10. List publication | BLOCKED | BLOCKED | BLOCKED | BLOCKED | BLOCKED | The application has publication and historical lists; no standalone automation stage exists. |
| 11. Contract | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | BLOCKED | The current contract script is limited to CC. |
| 12. Beneficiary final report | BLOCKED | BLOCKED | BLOCKED | BLOCKED | BLOCKED | No beneficiary submission stage is implemented in the runner. |
| 13. Follow-up and closure | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | BLOCKED | Existing automation is CC-specific and requires a beneficiary final report. |
| 14. Document management | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | Program-specific read-only selection is implemented; downloading the three files requires an eligible fictional closure. |
| 15. UIPPE | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | NOT_TESTED | Indicators were compared with the API in all five programs; the complete stage also requires verification of closure files. |
| 16. Fiduciary | NO_APLICA | BLOCKED | NO_APLICA | NO_APLICA | NO_APLICA | The local delivery service restricts fiduciary notices to PSA. The runner still needs a PSA-compatible integration path. |
| 17. Control body | NOT_TESTED | BLOCKED | BLOCKED | BLOCKED | BLOCKED | The script can locate fictional complaints from multiple programs, but the current runner rejects modules without `--programa` for non-CC programs. |

On December 14, 2026, visible Chromium verified that each program's indicator row matched the local API. The deliberate nonexistent application ID `99999999` exercised the blocked document path; it does not establish whether eligible closed records exist. Indicator/API agreement is not an independent audit of the underlying counts. The generated JSON and screenshots are under `evidencias/<program>/uippe/`.

The local `documentos/` directory contains the 2026 call and rules for CC and PSA, plus the gazette. The RHF, PS, and MFS directories contain no program-specific source documents. Their regulatory rules and institutional forms must be reviewed before implementing program-specific scenarios. The runner currently exposes 14 stages; user administration, list publication, and beneficiary final-report submission are not separate runner stages. The report stage does not yet implement editing, saving, or finalization. No complete five-program functional run or regulatory validation is claimed.

Run the read-only regression checks with:

```bash
uv run python -m unittest discover -s tests -v
uv run python -m compileall -q areas cc_automation tests flujo_integral.py
uv run -m areas.uippe --programa PSA --id <fictional-closed-application-id>
uv run -m areas.gestion_documental --programa PSA --id <fictional-closed-application-id>
```

The last two commands open visible Chromium and only read data. The application ID must refer to a fictional record in the local test instance. Existing user accounts and records must not be deleted or modified directly in PostgreSQL.

## Automatic multiprogram checks

The interactive runner is still the default. To run bounded checks without its menu:

```bash
uv run flujo_integral.py --automatico --excluir CC
uv run flujo_integral.py --automatico --programa PSA
uv run flujo_integral.py --automatico --excluir CC --solo-validacion
```

`--excluir` accepts one or more program codes separated by spaces. `--programa` selects one program. `--timeout` sets the maximum seconds for each subprocess (default: 30). A timeout, missing dependency, unsupported program, or unavailable service is recorded without stopping the remaining programs. The command exits with status 1 if any stage is `FAIL`, `BLOCKED`, or `NOT_TESTED`.

Validation mode performs read-only checks: Python syntax, required imports, module `--help` and declared program support, local frontend availability, account counts, configured PDF headers, and fictional scenario and duplicate counts where the local database can be queried. For an unambiguous scenario, it also checks existing intake, visit, legal, technical, and committee preconditions. It does not validate official document contents, all stage-specific eligibility, or the full health of every backend service. A successful account query verifies active accounts; it does not execute an application workflow.

Functional mode requests one initial authorization. The only headless functional adapter currently implemented is the **read-only UIPPE indicator comparison**. It checks the visible table against the authenticated API response and captures a screenshot. This is a partial UIPPE check, not verification of closure documents or independent verification of indicator calculations. Other stages are reported `NOT_TESTED` or `BLOCKED`: they still use interactive Chromium, lack a verified adapter, or are not implemented. In particular, this version does **not** automatically create, send, approve, publish, formalize, or close applications. It does not treat an exit code of zero as proof of a functional operation.

Results are written to `evidencias/automatico/<timestamp>/`: `resultado.json`, `resumen.md`, `resultados.csv`, and one folder per selected program. Screenshots and HTTP status/path information are captured by the headless indicator adapter. Credentials and session tokens are not written to the reports. `PASS` describes only the specific check performed; the percentage includes `BLOCKED` and `NOT_TESTED` entries in its denominator and is not an end-to-end pass rate. `NO_APLICA` is reserved for confirmed normative non-applicability; an implementation restriction alone is reported as `NOT_TESTED`.

Run the automated runner's own tests with:

```bash
uv run python -m unittest discover -s tests -v
```
