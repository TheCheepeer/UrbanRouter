"""
Proxy WebSocket do API Gateway para o Fleet Service.
Valida token JWT antes de aceitar a conexão e repassa mensagens
bidirecionalmente sem inspecionar o conteúdo.
"""

import asyncio
import logging

import orjson
import websockets
from app.auth.dependencies import token_validator
from app.config.settings import settings
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

router = APIRouter()
logger = logging.getLogger(__name__)

FLEET_WS_URL = settings.FLEET_WS_URL


@router.websocket("/v1/live/ws")
async def gateway_ws_proxy(client_ws: WebSocket):
    """Aceita conexão do frontend após validar JWT e abre proxy bidirecional para o fleet-service."""

    # ── Bypass de autenticação em desenvolvimento ─────────────────────────────
    if settings.skip_auth:
        logger.info("[WS Gateway] DEV_SKIP_AUTH ativo — aceitando conexão sem token.")
        claims_sub = "dev-user-00000000-0000-0000-0000-000000000000"
        internal_user_header = orjson.dumps(
            {
                "sub": claims_sub,
                "email": "dev@moveon.local",
                "name": "Dev User",
                "realm_access": {"roles": ["offline_access", "default-roles-moveon"]},
            }
        ).decode("utf-8")

        await client_ws.accept()
        try:
            async with websockets.connect(
                FLEET_WS_URL,
                additional_headers={"X-Internal-User": internal_user_header},
            ) as fleet_ws:
                logger.info("[WS Gateway] Conexão com fleet-service estabelecida (dev mode).")
                fwd = asyncio.create_task(_forward(client_ws, fleet_ws))
                bwd = asyncio.create_task(_backward(fleet_ws, client_ws))
                done, pending = await asyncio.wait(
                    [fwd, bwd], return_when=asyncio.FIRST_COMPLETED
                )
                for task in pending:
                    task.cancel()
        except WebSocketDisconnect:
            pass
        except websockets.exceptions.ConnectionClosed:
            pass
        except Exception as e:
            logger.error(f"[WS Gateway] Erro no proxy (dev): {e}")
            try:
                await client_ws.close(1011)
            except Exception:
                pass
        return

    # ── Fluxo normal com autenticação ─────────────────────────────────────────

    # 1. Extrair token: query param primeiro, depois header Authorization
    token = client_ws.query_params.get("token")
    if not token:
        auth_header = client_ws.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[len("Bearer ") :]

    if not token:
        await client_ws.close(code=4001)
        logger.warning("[WS Gateway] Handshake recusado: token ausente.")
        return

    # 2. Validar token
    try:
        claims = await token_validator.validate(token)
    except HTTPException as exc:
        if exc.status_code == 503:
            await client_ws.close(code=1011)
            logger.warning("[WS Gateway] Handshake recusado: JWKS indisponível.")
        else:
            await client_ws.close(code=4001)
            logger.warning(
                "[WS Gateway] Handshake recusado: token inválido ou expirado."
            )
        return

    # 3. Aceitar conexão e conectar ao fleet-service com X-Internal-User
    await client_ws.accept()
    logger.info(
        f"[WS Gateway] Conexão aceita para sub={claims.sub}. Conectando ao fleet-service: {FLEET_WS_URL}"
    )

    internal_user_header = orjson.dumps(
        {
            "sub": claims.sub,
            "email": claims.email,
            "name": claims.name,
            "realm_access": claims.realm_access,
        }
    ).decode("utf-8")

    try:
        async with websockets.connect(
            FLEET_WS_URL,
            additional_headers={"X-Internal-User": internal_user_header},
        ) as fleet_ws:
            logger.info("[WS Gateway] Conexão com fleet-service estabelecida.")
            fwd = asyncio.create_task(_forward(client_ws, fleet_ws))
            bwd = asyncio.create_task(_backward(fleet_ws, client_ws))
            done, pending = await asyncio.wait(
                [fwd, bwd], return_when=asyncio.FIRST_COMPLETED
            )
            for task in pending:
                task.cancel()
            logger.info("[WS Gateway] Proxy encerrado.")
    except WebSocketDisconnect:
        pass
    except websockets.exceptions.ConnectionClosed:
        pass
    except Exception as e:
        logger.error(f"[WS Gateway] Erro no proxy: {e}")
        try:
            await client_ws.close(1011)
        except Exception:
            pass


async def _forward(src: WebSocket, dst) -> None:
    """Repassa mensagens de texto do cliente para o fleet-service."""
    try:
        async for msg in src.iter_text():
            await dst.send(msg)
    except (WebSocketDisconnect, Exception):
        pass


async def _backward(src, dst: WebSocket) -> None:
    """Repassa mensagens do fleet-service para o cliente (texto ou binário)."""
    try:
        async for msg in src:
            if isinstance(msg, bytes):
                await dst.send_bytes(msg)
            else:
                await dst.send_text(msg)
    except (websockets.exceptions.ConnectionClosed, Exception):
        pass
