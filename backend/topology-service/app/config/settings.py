from functools import lru_cache
from typing import Optional

from pydantic import ConfigDict, computed_field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configurações do Topology Service via variáveis de ambiente."""

    # --- PROJETO ---
    API_V1_STR: str = "/v1"
    PROJECT_NAME: str = "MoveOn Topology-Service"
    ROOT_PATH: str = ""
    LOG_LEVEL: str = "INFO"

    # --- DATABASES ---
    POSTGRES_USER: str = "moveon"
    POSTGRES_HOST: str = "timescaledb"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "moveon_db"
    DB_PASSWORD_FILE: str = "/run/secrets/db_password"

    # Alternativa: DATABASE_URL direta (prioridade sobre composição)
    DATABASE_URL: Optional[str] = None

    # --- REDIS ---
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_URL: Optional[str] = None


    # --- CONFIGURAÇÃO ---
    CONFIG_SERVICE_URL: str = "http://config-service:8000"

    model_config = ConfigDict(
        env_file=".env", case_sensitive=True, extra="ignore", frozen=True
    )

    @computed_field
    @property
    def database_password(self) -> str:
        """Lê o secret do Docker apenas na inicialização."""
        try:
            with open(self.DB_PASSWORD_FILE, "r") as f:
                return f.read().strip()
        except FileNotFoundError:
            # Em desenvolvimento local, pode não ter o secret file
            return "moveon"

    @computed_field
    @property
    def sqlalchemy_database_uri(self) -> str:
        """Monta a URI de conexão assíncrona. DATABASE_URL tem prioridade."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.database_password}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @computed_field
    @property
    def redis_dsn(self) -> str:
        """Monta a URL de conexão Redis. REDIS_URL tem prioridade."""
        if self.REDIS_URL:
            return self.REDIS_URL
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retorna instância singleton das configurações."""
    return Settings()


# Instância global para acesso direto
settings = get_settings()
