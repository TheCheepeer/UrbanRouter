# ==========================================
# 1. BASE
# ==========================================
FROM python:3.13-slim as base

# Otimizações de performance e log do Python
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# Dependências de sistema necessárias em runtime (cairosvg)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    libffi8 \
    shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

# ==========================================
# 2. BUILDER
# ==========================================
FROM base as builder

# Dependências de compilação (só necessárias no build)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# O PULO DO GATO: Criamos e ativamos o ambiente virtual
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Atualiza as ferramentas base
RUN pip install --no-cache-dir --upgrade pip wheel setuptools

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# ==========================================
# 3. DEVELOPMENT
# ==========================================
FROM base as development

# Trazemos apenas as bibliotecas já compiladas
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

EXPOSE 8000

# O código não precisa de COPY porque virá do volume do docker-compose
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ==========================================
# 4. PRODUCTION (A Fortaleza - Zero Trust)
# ==========================================
FROM base as production

# Trazemos apenas as bibliotecas já compiladas (superfície de ataque reduzida)
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Segurança (Princípio do Menor Privilégio): Usuário não-root
RUN groupadd -g 1000 moveongroup && \
    useradd -u 1000 -g moveongroup -s /bin/sh -m moveonuser

COPY --chown=moveonuser:moveongroup . .

# Abandona os privilégios de root permanentemente
USER moveonuser

EXPOSE 8000

# Execução otimizada para produção: sem reload, pronto para gerenciar milhares de conexões
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]