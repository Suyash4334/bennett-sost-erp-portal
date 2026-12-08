#!/bin/bash
set -e
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

PYTHON_BIN="python3"
command -v python3 >/dev/null 2>&1 || PYTHON_BIN="python"

if [ ! -x "venv/bin/python" ] || ! ./venv/bin/python -c "import fastapi, uvicorn, sqlalchemy, alembic" >/dev/null 2>&1; then
  echo "Setting up Python virtual environment for this machine..."
  rm -rf venv
  $PYTHON_BIN -m venv venv
  ./venv/bin/pip install -r requirements.txt
fi

./venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
