import re
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from framework.browser import start_browser
from framework.capture import Capture
from framework.config import Config
from framework.reporting import save_csv, save_json


def pytest_configure(config):
    config.addinivalue_line("markers", "mutates: requiere un entorno aislado y autorización explícita")


def pytest_runtest_setup(item):
    if item.get_closest_marker("mutates"):
        pytest.fail("Pruebas que modifican datos deshabilitadas: el aislamiento aún no está implementado")


@pytest.fixture(scope="session")
def settings():
    return Config()


@pytest.fixture
def browser(settings, request):
    name = re.sub(r"[^a-zA-Z0-9_.-]", "_", request.node.nodeid)
    folder = settings.output / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}" / name
    folder.mkdir(parents=True, exist_ok=True)
    driver = None
    capture = None
    try:
        driver = start_browser(settings)
        capture = Capture(driver)
        yield driver
    finally:
        if driver:
            try:
                driver.save_screenshot(str(folder / "pantalla.png"))
            finally:
                if capture:
                    capture.close()
                    save_json(folder / "eventos.json", capture.events)
                    save_csv(folder / "eventos.csv", capture.events, ["event", "method", "url", "status", "error", "level", "text"])
                driver.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if not hasattr(item.config, "audit_reports"):
        item.config.audit_reports = []
    item.config.audit_reports.append({"test": report.nodeid, "phase": report.when, "outcome": report.outcome, "duration_seconds": round(report.duration, 6)})


def pytest_sessionfinish(session, exitstatus):
    output = Config().output
    output.mkdir(parents=True, exist_ok=True)
    rows = getattr(session.config, "audit_reports", [])
    name = f"ejecucion-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    save_json(output / f"{name}.json", {"exit_status": int(exitstatus), "results": rows})
    save_csv(output / f"{name}.csv", rows, ["test", "phase", "outcome", "duration_seconds"])
