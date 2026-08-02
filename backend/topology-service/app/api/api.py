"""Main API router — aggregates all endpoint routers."""

from fastapi import APIRouter

from app.api.endpoints.admin import router as admin_router
from app.api.endpoints.search import router as search_router
from app.api.endpoints.shapes import router as shapes_router
from app.api.endpoints.status import router as status_router
from app.api.endpoints.stops import router as stops_router

router = APIRouter()

router.include_router(status_router)
router.include_router(shapes_router)
router.include_router(stops_router)
router.include_router(search_router)
router.include_router(admin_router)
