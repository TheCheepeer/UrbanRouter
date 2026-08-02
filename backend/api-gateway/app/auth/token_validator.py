from __future__ import annotations

import logging

from app.auth.exceptions import IdentityServiceUnavailableError
from app.auth.jwks_cache import JWKSCache
from app.auth.schemas import UserClaims
from app.config.settings import Settings
from fastapi import HTTPException, Request
from jose import ExpiredSignatureError, JWTError, jwk, jwt

logger = logging.getLogger(__name__)

# Claims fake retornados quando DEV_SKIP_AUTH está ativo
_DEV_CLAIMS = UserClaims(
    sub="dev-user-00000000-0000-0000-0000-000000000000",
    email="dev@moveon.local",
    name="Dev User",
    realm_access={"roles": ["offline_access", "default-roles-moveon"]},
)


class TokenValidator:
    """Validates Keycloak JWTs using public keys from JWKSCache."""

    def __init__(self, settings: Settings, jwks_cache: JWKSCache) -> None:
        self._settings = settings
        self._jwks_cache = jwks_cache

    async def validate(self, token: str, ip: str = "-") -> UserClaims:
        """
        Validate the JWT signature and claims.

        Raises:
            HTTPException 401 — invalid/expired token or bad claims
            HTTPException 503 — JWKS endpoint unavailable
        """
        # Bypass de autenticação em desenvolvimento
        if self._settings.skip_auth:
            logger.debug("auth.skip_auth sub=%s ip=%s", _DEV_CLAIMS.sub, ip)
            return _DEV_CLAIMS
        try:
            keys = await self._jwks_cache.get_keys()
        except IdentityServiceUnavailableError:
            logger.error("auth.jwks_unavailable ip=%s", ip)
            raise HTTPException(
                status_code=503,
                detail="Serviço de identidade indisponível",
            )

        if not keys:
            logger.error("auth.jwks_unavailable ip=%s reason=empty_key_list", ip)
            raise HTTPException(
                status_code=503,
                detail="Serviço de identidade indisponível",
            )

        # Try each key until one validates the token.
        last_error: Exception | None = None
        for raw_key in keys:
            try:
                public_key = jwk.construct(raw_key)
                payload = jwt.decode(
                    token,
                    public_key,
                    algorithms=["RS256"],
                    issuer=self._settings.keycloak_issuer,
                    options={"verify_exp": True, "verify_aud": False},
                )
                claims = UserClaims(
                    sub=payload["sub"],
                    email=payload.get("email", ""),
                    name=payload.get("name"),
                    realm_access=payload.get("realm_access", {}),
                )
                logger.info("auth.token_valid sub=%s ip=%s", claims.sub, ip)
                return claims
            except ExpiredSignatureError as exc:
                last_error = exc
                break  # expiry is key-independent; no point trying other keys
            except JWTError as exc:
                last_error = exc
                continue  # try next key

        logger.warning(
            "auth.token_invalid ip=%s reason=%s",
            ip,
            str(last_error)[:100],
        )
        raise HTTPException(
            status_code=401,
            detail="Token inválido ou expirado",
        )

    async def __call__(self, request: Request) -> UserClaims:
        """FastAPI dependency — extracts and validates the Bearer token."""
        # Bypass de autenticação em desenvolvimento
        if self._settings.skip_auth:
            logger.debug("auth.skip_auth (http) ip=%s", request.client.host if request.client else "-")
            return _DEV_CLAIMS

        ip = request.client.host if request.client else "-"

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            logger.warning(
                "auth.token_invalid ip=%s reason=missing_or_invalid_bearer", ip
            )
            raise HTTPException(
                status_code=401,
                detail="Token inválido ou expirado",
            )

        token = auth_header[len("Bearer ") :]
        if not token:
            logger.warning("auth.token_invalid ip=%s reason=empty_token", ip)
            raise HTTPException(
                status_code=401,
                detail="Token inválido ou expirado",
            )

        return await self.validate(token, ip=ip)
