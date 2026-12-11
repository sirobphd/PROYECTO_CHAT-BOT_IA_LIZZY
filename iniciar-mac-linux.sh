#!/bin/sh
cd "$(dirname "$0")"
if command -v python3 >/dev/null 2>&1; then exec python3 server.py; fi
echo "No se encontró Python 3. Instálalo desde https://www.python.org/downloads/"
