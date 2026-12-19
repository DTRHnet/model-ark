#!/bin/sh
cd "$(dirname "$0")"
if ! python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2>/dev/null; then
  echo "Model Ark needs Python 3.9 or newer, and it was not found."
  echo "Install it from https://www.python.org/downloads/ then run this again."
  echo "Nothing else to install - no dependencies."
  exit 1
fi
exec python3 model_ark_ui.py
