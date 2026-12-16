#!/bin/sh
# Descarga el Catálogo Nacional de Códigos Postales de SEPOMEX.
# El archivo no se versiona: se guarda en data/catalogo_postal/ (ignorado por Git).
set -eu

DESTINO="${1:-$(dirname "$0")/../../data/catalogo_postal}"
URL="https://www.correosdemexico.gob.mx/datosabiertos/cp/cpdescarga.txt"

mkdir -p "$DESTINO"
if curl -fsSL "$URL" -o "$DESTINO/cpdescarga.txt"; then
  echo "Catálogo postal en $DESTINO/cpdescarga.txt"
else
  echo "No se pudo descargar el catálogo desde $URL" >&2
  echo "Descárguelo manualmente desde https://www.correosdemexico.gob.mx/sslservicios/consultacp/descarga.aspx" >&2
  exit 1
fi
