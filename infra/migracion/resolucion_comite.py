#!/usr/bin/env python3
"""Migra el histórico de resoluciones del Comité de Expediente Digital a Dictaminación.

La exportación es de solo lectura. La importación es idempotente por acto y
huella, no pisa actos vigentes del nuevo escritor y se puede revertir por lote.
La reconciliación compara identificadores, resultados, fechas, conteos y
documentos. La activación institucional del nuevo propietario es un paso aparte:
este script no modifica el expediente.

Uso:
  uv run --directory services/orquestador python infra/migracion/resolucion_comite.py \
      --expediente http://127.0.0.1:8012 \
      --dictaminacion http://127.0.0.1:8013 \
      --token demo_local_token --lote mig-04

Opciones: --revertir, --solo-reconciliar, --manifiesto archivo.json, --dry-run.
"""

import argparse
import json
import sys
from pathlib import Path
from urllib import error, request

CABECERAS = {
    "X-Clase": "servicio",
    "X-Puesto": "orquestador",
    "X-Usuario-Id": "0",
}


def llamar(base: str, metodo: str, ruta: str, token: str, cuerpo: dict | None = None,
           operacion_id: str = "") -> dict:
    datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8") if cuerpo is not None else None
    cabeceras = {"Content-Type": "application/json", "X-Interno": token, **CABECERAS}
    if operacion_id:
        cabeceras["X-Operacion-ID"] = operacion_id
    peticion = request.Request(f"{base.rstrip('/')}{ruta}", data=datos, headers=cabeceras, method=metodo)
    try:
        with request.urlopen(peticion, timeout=120) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))
    except error.HTTPError as exc:
        detalle = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"HTTP {exc.code} en {metodo} {ruta}: {detalle}") from exc
    except error.URLError as exc:
        raise SystemExit(f"No responde {base}: {exc.reason}") from exc


def exportar(expediente: str, token: str) -> dict:
    return llamar(expediente, "GET", "/interno/v1/comite/resoluciones/exportar", token)


def importar(dictaminacion: str, token: str, lote: str, registros: list[dict]) -> dict:
    return llamar(
        dictaminacion, "POST", "/interno/v1/resoluciones-comite/importar", token,
        {"lote": lote, "registros": registros},
    )


def reconciliar(dictaminacion: str, token: str, registros: list[dict]) -> dict:
    return llamar(
        dictaminacion, "POST", "/interno/v1/resoluciones-comite/reconciliar", token,
        {"registros": registros},
    )


def revertir(dictaminacion: str, token: str, lote: str) -> dict:
    return llamar(
        dictaminacion, "POST", "/interno/v1/resoluciones-comite/importar/revertir", token,
        {"lote": lote}, operacion_id=f"reversion-migracion:{lote}"[:64],
    )


def ejecutar(args) -> int:
    manifiesto = None
    if args.manifiesto:
        manifiesto = json.loads(Path(args.manifiesto).read_text(encoding="utf-8"))
    origen = manifiesto or exportar(args.expediente, args.token)
    registros = origen.get("registros") or []
    print(json.dumps({"origen": origen.get("total", len(registros)), "lote": args.lote}, ensure_ascii=False))
    if args.dry_run:
        print(json.dumps({"dry_run": True, "registros": len(registros)}, ensure_ascii=False))
        return 0
    if args.revertir:
        resultado = revertir(args.dictaminacion, args.token, args.lote)
        print(json.dumps(resultado, ensure_ascii=False))
        return 0
    if not args.solo_reconciliar:
        resultado = importar(args.dictaminacion, args.token, args.lote, registros)
        print(json.dumps(resultado, ensure_ascii=False))
        if resultado.get("conflictos"):
            return 1
    conciliacion = reconciliar(args.dictaminacion, args.token, registros)
    print(json.dumps(conciliacion, ensure_ascii=False))
    return 0 if conciliacion.get("cuadra") else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--expediente", default="http://127.0.0.1:8012")
    parser.add_argument("--dictaminacion", default="http://127.0.0.1:8013")
    parser.add_argument("--token", default="fepi_interno_dev")
    parser.add_argument("--lote", default="mig-04")
    parser.add_argument("--manifiesto")
    parser.add_argument("--revertir", action="store_true")
    parser.add_argument("--solo-reconciliar", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return ejecutar(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
