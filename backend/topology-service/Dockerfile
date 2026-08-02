# ==========================================
# 1. BASE (Configurações Globais & Dependências de Runtime)
# ==========================================
FROM python:3.13-slim-bookworm as base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# Bibliotecas de tempo de execução (Runtime).
RUN apt-get update && apt-get install -y --no-install-recommends \
    gdal-bin \
    libgdal32 \
    libgeos-c1v5 \
    proj-bin \
    libproj25 \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# ==========================================
# 2. BUILDER (Compilação de dependências)
# ==========================================
FROM base as builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgdal-dev \
    libgeos-dev \
    libproj-dev \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir --upgrade pip wheel setuptools
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# ==========================================
# 3. DEVELOPMENT (Hot-reload para desenvolvimento)
# ==========================================
FROM base as development

COPY --from=builder /opt/venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /app

EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--reload"]

# ==========================================
# 4. PRODUCTION (Zero Trust)
# ==========================================
FROM base as production

COPY --from=builder /opt/venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /app

# Segurança: Usuário sem privilégios
RUN groupadd -g 1000 moveongroup && \
    useradd -u 1000 -g moveongroup -s /bin/sh -m moveonuser

COPY --chown=moveonuser:moveongroup . .

USER moveonuser
EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "2"]
