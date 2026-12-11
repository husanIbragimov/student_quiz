from typing import Annotated

from fastapi import APIRouter, Depends, status

from src.apps.auth.dependencies import CurrentUser, get_superuser
from src.apps.content.models import ContentKind
from src.apps.content.schemas import AdminPageIn, AdminPageOut, AdminPageUpdate, PageOut
from src.apps.content.service import ContentService

router = APIRouter(prefix="/content", tags=["content"])
admin_router = APIRouter(
    prefix="/admin/content", tags=["admin"], dependencies=[Depends(get_superuser)]
)

ServiceDep = Annotated[ContentService, Depends()]


@router.get("/{kind}")
async def read_content(kind: ContentKind, user: CurrentUser, service: ServiceDep) -> list[PageOut]:
    return await service.read(kind, user.language)


@admin_router.get("")
async def list_pages(service: ServiceDep) -> list[AdminPageOut]:
    return await service.list()


@admin_router.post("", status_code=status.HTTP_201_CREATED)
async def create_page(data: AdminPageIn, service: ServiceDep) -> AdminPageOut:
    return await service.create(data)


@admin_router.patch("/{page_id}")
async def update_page(page_id: int, data: AdminPageUpdate, service: ServiceDep) -> AdminPageOut:
    return await service.update(page_id, data)


@admin_router.delete("/{page_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_page(page_id: int, service: ServiceDep) -> None:
    await service.delete(page_id)
