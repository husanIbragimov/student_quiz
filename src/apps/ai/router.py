from typing import Annotated

from fastapi import APIRouter, Depends, Form, UploadFile, status

from src.apps.ai.schemas import DEFAULT_NEW_QUESTIONS, Count, GenerationOut, LimitsOut, Prompt
from src.apps.ai.service import GenerationService
from src.apps.auth.dependencies import CurrentUser, UserRateLimit
from src.apps.auth.schemas import Language
from src.common.schemas import Page, PageDep

router = APIRouter(prefix="/ai", tags=["ai"])

ServiceDep = Annotated[GenerationService, Depends()]


@router.post(
    "/generations",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(UserRateLimit(times=10, seconds=60))],
)
async def create_generation(
    user: CurrentUser,
    service: ServiceDep,
    file: UploadFile | None = None,
    prompt: Prompt = "",
    category_id: Annotated[int | None, Form()] = None,
    quiz_id: Annotated[int | None, Form()] = None,
    count: Count = DEFAULT_NEW_QUESTIONS,
    language: Annotated[Language | None, Form()] = None,
) -> GenerationOut:
    """Starts making a draft quiz. Then poll `GET /ai/generations/{id}` until it is done."""
    return await service.create(user, file, prompt, category_id, quiz_id, count, language)


@router.get("/generations")
async def list_generations(
    user: CurrentUser, params: PageDep, service: ServiceDep
) -> Page[GenerationOut]:
    return await service.list(user, params)


@router.get("/generations/{generation_id}")
async def get_generation(
    generation_id: int, user: CurrentUser, service: ServiceDep
) -> GenerationOut:
    return await service.get(generation_id, user)


@router.get("/limits")
async def get_limits(user: CurrentUser, service: ServiceDep) -> LimitsOut:
    return await service.limits(user)
