#!/bin/bash
set -e
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "=========================================================="
echo " Starting Bennett University — College ERP Portal"
echo "=========================================================="

chmod +x backend/run.sh stop.sh 2>/dev/null || true
./stop.sh >/dev/null 2>&1 || true

# 1. Ensure Python virtual environment is valid for THIS machine
cd "$DIR/backend"
PYTHON_BIN=""
if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "ERROR: Python 3 is not installed. Please install Python 3.10+ first."
  exit 1
fi

if [ ! -x "venv/bin/python" ] || ! ./venv/bin/python -c "import fastapi, uvicorn, sqlalchemy, alembic, openpyxl" >/dev/null 2>&1; then
  echo "[Setup] Configuring Python virtual environment for this machine..."
  rm -rf venv
  $PYTHON_BIN -m venv venv
  ./venv/bin/pip install --upgrade pip >/dev/null 2>&1 || true
  ./venv/bin/pip install -r requirements.txt
fi

# 2. Launch FastAPI Backend on port 8000
echo "[1/2] Launching Python FastAPI Backend on port 8000..."
nohup ./venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 > backend.log 2>&1 &
BACKEND_PID=$!
echo "Backend started with PID: $BACKEND_PID"

# Wait up to 15s for backend health check so Vite proxy never returns 500
for i in {1..15}; do
  if curl -s http://localhost:8000/api/health >/dev/null 2>&1; then
    echo "Backend API is healthy at http://localhost:8000"
    break
  fi
  sleep 1
done

# 3. Ensure Frontend dependencies are valid for THIS machine
cd "$DIR/frontend"
if [ ! -d "node_modules" ] || [ ! -x "node_modules/.bin/vite" ]; then
  echo "[Setup] Installing frontend npm dependencies for this machine..."
  npm install
fi

echo "[2/2] Launching React+Vite Frontend on port 5173..."
npm run dev -- --host 0.0.0.0 --port 5173
