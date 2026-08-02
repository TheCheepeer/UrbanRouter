from app.auth.jwks_cache import JWKSCache
from app.auth.token_validator import TokenValidator
from app.config.settings import settings

jwks_cache = JWKSCache(
    keycloak_jwks_url=settings.keycloak_jwks_url,
    ttl=settings.KEYCLOAK_JWKS_TTL,
)

token_validator = TokenValidator(settings=settings, jwks_cache=jwks_cache)
