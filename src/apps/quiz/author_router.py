from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.apps.auth.dependencies import CurrentUser
from src.apps.quiz.schemas import (
    OrderIn,
    QuestionIn,
    QuestionOut,
    QuizCreate,
    QuizDetail,
    QuizOut,
    QuizUpdate,
)
from src.apps.quiz.service import QuizService
from src.common.schemas import Page, PageDep

router = APIRouter(tags=["quiz: author"])

ServiceDep = Annotated[QuizService, Depends()]


# ---------- Quiz ----------
@router.get("/quizzes/my")
async def list_my_quizzes(user: CurrentUser, params: PageDep, service: ServiceDep) -> Page[QuizOut]:
    return await service.list(user, params)


@router.post("/quizzes", status_code=status.HTTP_201_CREATED)
async def create_quiz(data: QuizCreate, user: CurrentUser, service: ServiceDep) -> QuizOut:
    return await service.create(data, user)


@router.get("/quizzes/{quiz_id}")
async def get_quiz(quiz_id: int, user: CurrentUser, service: ServiceDep) -> QuizDetail:
    return await service.get(quiz_id, user)


@router.patch("/quizzes/{quiz_id}")
async def update_quiz(
    quiz_id: int, data: QuizUpdate, user: CurrentUser, service: ServiceDep
) -> QuizOut:
    return await service.update(quiz_id, data, user)


@router.delete("/quizzes/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_quiz(quiz_id: int, user: CurrentUser, service: ServiceDep) -> None:
    await service.delete(quiz_id, user)


@router.post("/quizzes/{quiz_id}/publish")
async def publish_quiz(quiz_id: int, user: CurrentUser, service: ServiceDep) -> QuizOut:
    return await service.publish(quiz_id, user)


# ---------- Questions ----------
@router.post("/quizzes/{quiz_id}/questions", status_code=status.HTTP_201_CREATED)
async def add_question(
    quiz_id: int, data: QuestionIn, user: CurrentUser, service: ServiceDep
) -> QuestionOut:
    return await service.add_question(quiz_id, data, user)


@router.put("/quizzes/{quiz_id}/questions/order", status_code=status.HTTP_204_NO_CONTENT)
async def reorder_questions(
    quiz_id: int, data: OrderIn, user: CurrentUser, service: ServiceDep
) -> None:
    await service.reorder(quiz_id, data, user)


@router.put("/questions/{question_id}")
async def update_question(
    question_id: int, data: QuestionIn, user: CurrentUser, service: ServiceDep
) -> QuestionOut:
    return await service.update_question(question_id, data, user)


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(question_id: int, user: CurrentUser, service: ServiceDep) -> None:
    await service.delete_question(question_id, user)
