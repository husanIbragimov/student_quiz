from typing import Annotated

from fastapi import APIRouter, Depends

from src.apps.auth.dependencies import CurrentUser
from src.apps.quiz.schemas import QuizCard
from src.apps.quiz.service import PublicQuizService
from src.common.schemas import Page, PageDep, SearchDep

router = APIRouter(prefix="/quizzes", tags=["quiz"])

ServiceDep = Annotated[PublicQuizService, Depends()]


@router.get("")
async def list_quizzes(
    user: CurrentUser,
    params: PageDep,
    service: ServiceDep,
    search: SearchDep = None,
    category_id: int | None = None,
) -> Page[QuizCard]:
    return await service.list(user, params, search, category_id)


@router.get("/by-code/{code}")
async def get_quiz_by_code(code: str, user: CurrentUser, service: ServiceDep) -> QuizCard:
    return await service.get(code, user)
