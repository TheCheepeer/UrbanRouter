import logging
from typing import Optional
from urllib.parse import quote

import httpx
from app.auth.dependencies import token_validator
from app.auth.schemas import RefreshResponse, TokenRequest, TokenResponse, UserClaims
from app.config.settings import settings
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/auth", tags=["Auth"])


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


@router.get("/login-url")
async def get_login_url(redirect_uri: Optional[str] = Query(default=None)):
    """
    Retorna a URL de autorização do Keycloak com parâmetros PKCE fixos.
    O cliente é responsável por gerar code_verifier e code_challenge (Req 6.1).
    """
    auth_url = (
        f"{settings.KEYCLOAK_URL}/realms/{settings.KEYCLOAK_REALM}"
        "/protocol/openid-connect/auth"
    )
    params = (
        f"response_type=code"
        f"&client_id={settings.KEYCLOAK_CLIENT_ID}"
        f"&scope=openid+profile+email"
    )
    if redirect_uri:
        params += f"&redirect_uri={quote(redirect_uri, safe='')}"

    return {"login_url": f"{auth_url}?{params}"}


@router.post("/token", response_model=TokenResponse)
async def exchange_token(body: TokenRequest, request: Request):
    """
    Troca authorization code + code_verifier + redirect_uri por tokens (Req 6.2, 9.4).
    """
    # Req 9.4: code_verifier é obrigatório (Pydantic já garante campo não-None,
    # mas validamos string vazia explicitamente)
    if not body.code_verifier:
        raise HTTPException(status_code=400, detail="code_verifier é obrigatório")

    ip = request.client.host if request.client else "-"

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            settings.keycloak_token_url,
            data={
                "grant_type": "authorization_code",
                "client_id": settings.KEYCLOAK_CLIENT_ID,
                "code": body.code,
                "code_verifier": body.code_verifier,
                "redirect_uri": body.redirect_uri,
            },
        )

    if resp.status_code != 200:
        logger.warning(
            "auth.keycloak_error endpoint=token status=%d ip=%s",
            resp.status_code,
            ip,
        )
        error = (
            resp.json().get("error_description")
            or resp.json().get("error")
            or resp.text
        )
        raise HTTPException(status_code=401, detail=error)

    logger.info("auth.login_success ip=%s", ip)
    data = resp.json()
    return TokenResponse(
        access_token=data["access_token"],
        refresh_token=data["refresh_token"],
        expires_in=data["expires_in"],
        token_type=data.get("token_type", "Bearer"),
    )


@router.post("/refresh", response_model=RefreshResponse)
async def refresh_token(body: RefreshRequest, request: Request):
    """
    Renova o access_token via refresh_token (Req 6.3).
    """
    ip = request.client.host if request.client else "-"

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            settings.keycloak_token_url,
            data={
                "grant_type": "refresh_token",
                "client_id": settings.KEYCLOAK_CLIENT_ID,
                "refresh_token": body.refresh_token,
            },
        )

    if resp.status_code != 200:
        logger.warning(
            "auth.keycloak_error endpoint=refresh status=%d ip=%s",
            resp.status_code,
            ip,
        )
        error = (
            resp.json().get("error_description")
            or resp.json().get("error")
            or resp.text
        )
        raise HTTPException(status_code=401, detail=error)

    logger.info("auth.token_refreshed ip=%s", ip)
    data = resp.json()
    return RefreshResponse(
        access_token=data["access_token"],
        refresh_token=data["refresh_token"],
        expires_in=data["expires_in"],
        token_type=data.get("token_type", "Bearer"),
    )


@router.post("/logout", status_code=204)
async def logout(body: LogoutRequest, request: Request):
    """
    Invalida o refresh_token no Keycloak (Req 6.4).
    Retorna 204 No Content em sucesso.
    """
    ip = request.client.host if request.client else "-"
    logger.info("auth.logout ip=%s", ip)

    async with httpx.AsyncClient() as client:
        await client.post(
            settings.keycloak_logout_url,
            data={
                "client_id": settings.KEYCLOAK_CLIENT_ID,
                "refresh_token": body.refresh_token,
            },
        )

    return Response(status_code=204)


@router.get("/me")
async def get_me(claims: UserClaims = Depends(token_validator)):
    """
    Retorna os claims do usuário autenticado (Req 6.5, 6.6).
    Requer Bearer token válido.
    """
    return {
        "sub": claims.sub,
        "email": claims.email,
        "name": claims.name,
        "roles": claims.roles,
    }
