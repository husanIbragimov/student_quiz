"""All API routes. A new app adds its router here."""

from fastapi import APIRouter

from src.apps.auth.auth_router import router as auth_router
from src.apps.auth.user_router import router as user_router
from src.apps.category.router import router as category_router
from src.apps.file.router import router as file_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(user_router)
api_router.include_router(category_router)
api_router.include_router(file_router)
