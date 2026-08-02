from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # --- PROJETO ---
    PROJECT_NAME: str = "MoveOn API Gateway"
    ENV: str = "development"
    LOG_LEVEL: str = "info"

    # --- FLEET SERVICE ---
    FLEET_SERVICE_URL: str = "http://fleet-service:8000"
    FLEET_WS_URL: str = "ws://fleet-service:8000/v1/live/ws"

    # --- TOPOLOGY SERVICE ---
    TOPOLOGY_SERVICE_URL: str = "http://topology-service:8001"

    # --- CONFIG SERVICE ---
    CONFIG_SERVICE_URL: str = "http://config-service:8000"

    # --- CORS ---
    ALLOWED_ORIGIN: str = "*"

    # --- REDIS ---
    REDIS_URL: str = ""


    # --- ASSETS ---
    FLAGS_DIR: str = "/usr/share/nginx/html/public/flags"
    ICONS_DIR: str = "/usr/share/nginx/html/public/icons"

    # --- KEYCLOAK ---
    KEYCLOAK_URL: str = "http://localhost:8081"
    KEYCLOAK_REALM: str = "moveon"
    KEYCLOAK_CLIENT_ID: str = "moveon-gateway"
    KEYCLOAK_JWKS_TTL: int = 3600

    # --- DEV ---
    DEV_SKIP_AUTH: bool = False

    model_config = ConfigDict(
        env_file=".env", case_sensitive=True, extra="ignore", frozen=True
    )

    @property
    def is_production(self) -> bool:
        return self.ENV == "production"

    @property
    def skip_auth(self) -> bool:
        """DEV_SKIP_AUTH só funciona em ambiente de desenvolvimento."""
        return self.DEV_SKIP_AUTH and not self.is_production

    @property
    def keycloak_token_url(self) -> str:
        return f"{self.KEYCLOAK_URL}/realms/{self.KEYCLOAK_REALM}/protocol/openid-connect/token"

    @property
    def keycloak_jwks_url(self) -> str:
        return f"{self.KEYCLOAK_URL}/realms/{self.KEYCLOAK_REALM}/protocol/openid-connect/certs"

    @property
    def keycloak_logout_url(self) -> str:
        return f"{self.KEYCLOAK_URL}/realms/{self.KEYCLOAK_REALM}/protocol/openid-connect/logout"

    @property
    def keycloak_issuer(self) -> str:
        return f"{self.KEYCLOAK_URL}/realms/{self.KEYCLOAK_REALM}"


# Instância única global
settings = Settings()
