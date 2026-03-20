# ==============================================================================
# Literary Editor Agent - Multi-stage Dockerfile
# ==============================================================================

# --- Stage 1: Build frontend ---
FROM node:22-alpine AS frontend-build

WORKDIR /app/literary_editor/frontend
COPY literary_editor/frontend/package.json literary_editor/frontend/package-lock.json* ./
RUN npm ci
COPY literary_editor/frontend/ ./
RUN npm run build

# --- Stage 2: Python application ---
FROM python:3.12-slim AS runtime

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy Python project files
COPY pyproject.toml uv.lock ./
COPY ov.conf ./

# Install Python dependencies
RUN uv sync --frozen --no-dev

# Copy application code
COPY common/ ./common/
COPY mcp_server.py ./
COPY main.py ./
COPY literary_editor/backend/ ./literary_editor/backend/

# Copy built frontend
COPY --from=frontend-build /app/literary_editor/frontend/dist ./literary_editor/frontend/dist

# Create data directories
RUN mkdir -p data literary_editor/backend/data

# Expose ports
# 8000 - Literary Editor FastAPI
# 2033 - OpenViking MCP Server
EXPOSE 8000 2033

# Default: start Literary Editor backend
CMD ["uv", "run", "uvicorn", "literary_editor.backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
