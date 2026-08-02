class IdentityServiceUnavailableError(Exception):
    """Raised when the Keycloak JWKS endpoint is unreachable or returns an error."""
