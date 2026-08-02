from abc import ABC, abstractmethod
from typing import Dict, Any

class SSOAdapter(ABC):
    """
    Base structural interface (Adapter Pattern) for SSO providers.
    Any provider (Keycloak, Auth0, Google) must implement these methods.
    """

    @abstractmethod
    def get_authorization_url(self, redirect_uri: str) -> str:
        """
        Returns the URL to redirect the user to the SSO provider's login.
        """
        pass

    @abstractmethod
    def exchange_code_for_token(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        """
        Exchanges the authorization code for access/identity tokens.
        Returns the response payload from the provider.
        """
        pass

    @abstractmethod
    def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """
        Fetches the user profile data using the access token.
        Returns a standardized dictionary with at least: 'sso_id', 'email', 'full_name'.
        """
        pass

    @abstractmethod
    def verify_token(self, token: str) -> bool:
        """
        Verifies if an access token is valid (signature, expiration, etc).
        """
        pass
