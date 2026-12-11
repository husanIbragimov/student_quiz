from typing import Annotated

from fastapi import APIRouter, Depends

from src.apps.auth.dependencies import get_superuser
from src.apps.quiz.schemas import QuizFields, QuizHide
from src.apps.quiz.service import AdminQuizService
from src.common.schemas import Page, PageDep, SearchDep

router = APIRouter(prefix="/admin/quizzes", tags=["admin"], dependencies=[Depends(get_superuser)])

ServiceDep = Annotated[AdminQuizService, Depends()]


@router.get("")
async def list_quizzes(
    params: PageDep, service: ServiceDep, search: SearchDep = None
) -> Page[QuizFields]:
    return await service.list(params, search)


@router.patch("/{quiz_id}")
async def hide_quiz(quiz_id: int, data: QuizHide, service: ServiceDep) -> QuizFields:
    return await service.hide(quiz_id, data)
