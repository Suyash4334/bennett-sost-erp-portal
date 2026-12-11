# Stage 1: Build React + TypeScript + Vite Frontend
FROM node:20-slim AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python FastAPI Backend + Static Frontend (Hugging Face Spaces UID 1000 / Port 7860)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ERP_DEMO_MODE=false \
    ERP_SEED_DEMO=true

# Create non-root user (UID 1000 required by Hugging Face Spaces)
RUN useradd -m -u 1000 user

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ ./backend/
COPY --from=frontend-builder /build/frontend/dist ./frontend/dist

RUN mkdir -p /app/backend/storage/uploads && chown -R 1000:1000 /app

USER user
WORKDIR /app/backend

# Pre-initialize Alembic schema & full 4-year / 520-student SOST dataset at build time for instant startup
RUN python -c "from app.migrate import prepare_database; from app.seed import seed_database; from app.seed_academic import seed_academic_structure; prepare_database(); seed_database(); seed_academic_structure()"

EXPOSE 7860

# Generate a fresh secret at container startup if ERP_SECRET_KEY isn't set via Space Secrets
CMD ["sh", "-c", "export ERP_SECRET_KEY=${ERP_SECRET_KEY:-$(python -c 'import secrets; print(secrets.token_urlsafe(48))')}; exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
