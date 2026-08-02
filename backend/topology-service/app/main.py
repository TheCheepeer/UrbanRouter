import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text  # <-- Importação adicionada aqui

from app.api.api import router as api_router
from app.config.settings import settings
from app.core.database import engine
from app.core.redis_client import redis_client

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

IS_PROD = os.getenv("ENV", "development") == "production"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia o ciclo de vida da aplicação: startup e shutdown."""
    logger.info(f"{settings.PROJECT_NAME}: Iniciando...")

    # --- Startup ---
    # Create tables if they don't exist (dev convenience — production uses Alembic)
    try:
        from app.models.base import Base
        import app.models  # noqa: F401 — ensure all models are imported

        async with engine.begin() as conn:
            # Garante a criação das extensões ANTES das tabelas
            EXTENSIONS = [
                "postgis",
                "postgis_topology",
                "uuid-ossp",
                "pg_trgm"
            ]
            for ext in EXTENSIONS:
                await conn.execute(text(f'CREATE EXTENSION IF NOT EXISTS "{ext}";'))
            
            # Agora o PostgreSQL já reconhece o tipo "geometry"
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database extensions and tables verified/created.")
    except Exception as e:
        logger.error(f"Failed to create database tables: {e}")

    try:
        await redis_client.connect()
    except Exception as e:
        logger.critical(f"Falha crítica ao conectar no Redis: {e}")

    yield

    # --- Shutdown ---
    logger.info(f"{settings.PROJECT_NAME}: Desligando...")

    await redis_client.disconnect()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    lifespan=lifespan,
    root_path=settings.ROOT_PATH,
    docs_url=f"{settings.API_V1_STR}/docs" if not IS_PROD else None,
    openapi_url=f"{settings.API_V1_STR}/openapi.json" if not IS_PROD else None,
)

# CORS — serviço interno, acessado apenas pelo API Gateway
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all API endpoint routers
app.include_router(api_router)