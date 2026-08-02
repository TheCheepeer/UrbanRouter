from contextlib import asynccontextmanager

from app.auth.dependencies import token_validator
from app.auth.schemas import UserClaims
from app.config.settings import settings
from app.core.redis_client import redis_client
from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
import httpx

@asynccontextmanager
async def lifespan(app: FastAPI):
    import logging
    logger = logging.getLogger(__name__)
    if settings.skip_auth:
        logger.warning("DEV_SKIP_AUTH ATIVO")
    await redis_client.connect()
    yield
    await redis_client.disconnect()


class HSTSMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

ALLOWED_ORIGINS = [settings.ALLOWED_ORIGIN] if settings.is_production else ["*"]

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    lifespan=lifespan,
    root_path="/api",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"] if settings.is_production else ["*"],
    allow_headers=["Content-Type", "Authorization"] if settings.is_production else ["*"],
)

if settings.is_production:
    app.add_middleware(HSTSMiddleware)


@app.get("/health", tags=["Status"])
async def health_check():
    return {"status": "ok", "service": "api-gateway"}

# --- Basic Proxy to topology-service for now ---
@app.get("/topology/{path:path}")
async def proxy_topology(path: str, request: Request):
    async with httpx.AsyncClient() as client:
        url = f"http://topology-service:8001/{path}"
        response = await client.request(
            method=request.method,
            url=url,
            headers=request.headers.raw,
            params=request.query_params,
        )
        return Response(content=response.content, status_code=response.status_code, headers=dict(response.headers))
