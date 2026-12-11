"""All API routes. A new app adds its router here."""

from fastapi import APIRouter

from src.apps.ai.router import router as ai_router
from src.apps.attempt.router import router as attempt_router
from src.apps.auth.auth_router import router as auth_router
from src.apps.auth.user_router import router as user_router
from src.apps.category.router import router as category_router
from src.apps.content.router import admin_router as content_admin_router
from src.apps.content.router import router as content_router
from src.apps.file.router import router as file_router
from src.apps.quiz.admin_router import router as quiz_admin_router
from src.apps.quiz.author_router import router as quiz_author_router
from src.apps.quiz.public_router import router as quiz_router
from src.apps.telegram.router import router as telegram_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(user_router)
api_router.include_router(category_router)
api_router.include_router(file_router)
api_router.include_router(quiz_router)
api_router.include_router(quiz_author_router)
api_router.include_router(attempt_router)
api_router.include_router(content_router)
api_router.include_router(content_admin_router)
api_router.include_router(quiz_admin_router)
api_router.include_router(telegram_router)
api_router.include_router(ai_router)
