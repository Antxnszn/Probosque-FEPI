"""Ensayo del manifiesto de migración del dictamen jurídico."""

import importlib.util
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]


def modulo():
    ruta = RAIZ / "infra" / "migracion" / "dictamen_juridico.py"
    spec = importlib.util.spec_from_file_location("migracion_dictamen", ruta)
    actual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(actual)
    return actual


def manifiesto(tmp_path):
    ruta = tmp_path / "manifiesto.json"
    ruta.write_text(json.dumps({"total": 2, "registros": [{"solicitud_id": 1}, {"solicitud_id": 2}]}), encoding="utf-8")
    return ruta


def test_dry_run_no_escribe(tmp_path, monkeypatch):
    migracion = modulo()
    llamadas = []
    monkeypatch.setattr(migracion, "importar", lambda *a, **k: llamadas.append("importar"))
    assert migracion.main(["--manifiesto", str(manifiesto(tmp_path)), "--dry-run"]) == 0
    assert llamadas == []


def test_importa_reconcilia_y_falla_si_no_cuadra(tmp_path, monkeypatch):
    migracion = modulo()
    conciliaciones = iter([{"cuadra": True}, {"cuadra": False, "diferencias": [{"solicitud_id": 2}]}])
    monkeypatch.setattr(migracion, "importar", lambda *a, **k: {"importados": 2, "conflictos": []})
    monkeypatch.setattr(migracion, "reconciliar", lambda *a, **k: next(conciliaciones))
    args = ["--manifiesto", str(manifiesto(tmp_path)), "--lote", "ensayo"]
    assert migracion.main(args) == 0
    assert migracion.main(args) == 1


def test_conflicto_de_importacion_no_reconcilia(tmp_path, monkeypatch):
    migracion = modulo()
    llamadas = []
    monkeypatch.setattr(migracion, "importar", lambda *a, **k: {"importados": 0, "conflictos": [{"solicitud_id": 1}]})
    monkeypatch.setattr(migracion, "reconciliar", lambda *a, **k: llamadas.append("reconciliar") or {"cuadra": True})
    assert migracion.main(["--manifiesto", str(manifiesto(tmp_path))]) == 1
    assert llamadas == []


def test_reversion_por_lote(tmp_path, monkeypatch):
    migracion = modulo()
    recibido = {}
    monkeypatch.setattr(migracion, "revertir", lambda base, token, lote: recibido.update(base=base, lote=lote) or {"lote": lote, "total": 2})
    assert migracion.main(["--manifiesto", str(manifiesto(tmp_path)), "--lote", "ensayo", "--revertir"]) == 0
    assert recibido["lote"] == "ensayo"
