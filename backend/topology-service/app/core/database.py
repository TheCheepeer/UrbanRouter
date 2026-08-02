from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config.settings import settings

# 1. Engine Assíncrono
engine = create_async_engine(
    settings.sqlalchemy_database_uri,
    pool_pre_ping=True,
    echo=False,
    pool_size=10,
    max_overflow=5,
    connect_args={
        "server_settings": {
            "synchronous_commit": "off",
            "jit": "off",
        }
    },
)

# 2. Base Declarativa para ORM
Base = declarative_base()

# 3. Fábrica de Sessões Assíncronas
AsyncSessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


# 4. Dependency Injection (FastAPI)
async def get_db():
    """Gera uma sessão assíncrona para uso em endpoints."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
