#!/bin/sh
# Sitúa Python en la carpeta del proyecto aunque el lanzador se abra desde otro sitio.
set -eu
cd "$(dirname "$0")"
exec python3 launch.py "$@"
