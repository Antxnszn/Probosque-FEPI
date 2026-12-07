#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${1:-seed}" in
  seed)
    docker compose -f infra/docker-compose.demo.yml up -d db db-init redis minio minio-init backend orquestador convocatorias expediente-digital dictaminacion formalizacion-seguimiento metricas-cierre frontend
    exec docker compose -f infra/docker-compose.demo.yml run --rm seed
    ;;
  e2e)
    exec docker compose -f infra/docker-compose.demo.yml run --rm e2e
    ;;
  limpiar-borradores)
    test "${2:-}" = "--confirmar" || { echo "Agrega --confirmar para borrar solo los borradores de demostración." >&2; exit 2; }
    exec docker compose -f infra/docker-compose.demo.yml run --rm seed uv run --no-sync python /workspace/infra/seed_demo.py limpiar-borradores --confirmar
    ;;
  *)
    echo "Uso: sh infra/demo.sh seed|e2e|limpiar-borradores --confirmar" >&2
    exit 2
    ;;
esac
