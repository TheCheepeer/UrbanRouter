import asyncio
import time

import httpx
from app.auth.exceptions import IdentityServiceUnavailableError


class JWKSCache:
    """In-memory cache for Keycloak public keys (JWKS) with TTL and thundering-herd protection."""

    def __init__(self, keycloak_jwks_url: str, ttl: int = 3600) -> None:
        self._url = keycloak_jwks_url
        self._ttl = ttl
        self._keys: list[dict] = []
        self._fetched_at: float = 0.0
        self._lock = asyncio.Lock()

    def _is_expired(self) -> bool:
        return (time.monotonic() - self._fetched_at) >= self._ttl

    async def get_keys(self) -> list[dict]:
        """Return cached keys, fetching from Keycloak if the cache is expired or empty."""
        if self._keys and not self._is_expired():
            return self._keys

        async with self._lock:
            # Re-check after acquiring the lock — another coroutine may have refreshed already.
            if self._keys and not self._is_expired():
                return self._keys

            await self._fetch()

        return self._keys

    async def refresh(self) -> None:
        """Force a cache refresh regardless of TTL."""
        async with self._lock:
            await self._fetch()

    async def _fetch(self) -> None:
        """Fetch JWKS from Keycloak. Must be called while holding self._lock."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(self._url, timeout=10.0)
                response.raise_for_status()
                data = response.json()
        except Exception as exc:
            raise IdentityServiceUnavailableError(
                f"Failed to fetch JWKS from {self._url}: {exc}"
            ) from exc

        self._keys = data.get("keys", [])
        self._fetched_at = time.monotonic()
