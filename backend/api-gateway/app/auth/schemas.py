from pydantic import BaseModel


class UserClaims(BaseModel):
    sub: str
    email: str
    name: str | None = None
    realm_access: dict = {}

    @property
    def roles(self) -> list[str]:
        return self.realm_access.get("roles", [])


class TokenRequest(BaseModel):
    code: str
    code_verifier: str  # obrigatório — Req 9.4
    redirect_uri: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "Bearer"


class RefreshResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "Bearer"
