from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.apps.attempt.schemas import (
    AnswerIn,
    AnyAttemptOut,
    AttemptOut,
    HistoryItem,
    RatingIn,
    RatingOut,
    ResultOut,
)
from src.apps.attempt.service import AttemptService
from src.apps.auth.dependencies import CurrentUser
from src.common.schemas import Page, PageDep

router = APIRouter(tags=["attempt"])

ServiceDep = Annotated[AttemptService, Depends()]


@router.post("/quizzes/by-code/{code}/attempts")
async def start_attempt(code: str, user: CurrentUser, service: ServiceDep) -> AttemptOut:
    return await service.start(code, user)


@router.put("/quizzes/{quiz_id}/rating")
async def rate_quiz(
    quiz_id: int, data: RatingIn, user: CurrentUser, service: ServiceDep
) -> RatingOut:
    return await service.rate(quiz_id, data, user)


@router.get("/attempts")
async def list_attempts(
    user: CurrentUser, params: PageDep, service: ServiceDep
) -> Page[HistoryItem]:
    return await service.history(user, params)


@router.get("/attempts/{attempt_id}")
async def get_attempt(attempt_id: int, user: CurrentUser, service: ServiceDep) -> AnyAttemptOut:
    return await service.get(attempt_id, user)


@router.put("/attempts/{attempt_id}/answers/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def save_answer(
    attempt_id: int, question_id: int, data: AnswerIn, user: CurrentUser, service: ServiceDep
) -> None:
    await service.answer(attempt_id, question_id, data, user)


@router.post("/attempts/{attempt_id}/finish")
async def finish_attempt(attempt_id: int, user: CurrentUser, service: ServiceDep) -> ResultOut:
    return await service.finish(attempt_id, user)
