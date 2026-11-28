#!/usr/bin/env bash
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then
  echo "No se encontró Python 3. Abriendo LIZZY sin IA (solo guía de temas)..."
  (open index.html 2>/dev/null || xdg-open index.html) ; exit 0
fi
python3 -m pip install -q -r requirements.txt 2>/dev/null || python3 -m pip install -q --user -r requirements.txt
python3 server.py
