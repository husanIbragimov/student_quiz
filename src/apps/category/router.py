from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, UploadFile, status

from src.apps.auth.dependencies import get_superuser
from src.apps.category.schemas import (
    CategoryCreate,
    CategoryDetail,
    CategoryOut,
    CategoryTree,
    CategoryUpdate,
)
from src.apps.category.service import CategoryService
from src.common.schemas import Page, PageDep, SearchDep
from src.services.storage import delete_file

router = APIRouter(prefix="/category", tags=["category"])

ServiceDep = Annotated[CategoryService, Depends()]
admin_only = [Depends(get_superuser)]


# ---------- Public ----------
@router.get("/list")
async def list_categories(
    params: PageDep,
    service: ServiceDep,
    search: SearchDep = None,
    parent_id: int | None = None,
) -> Page[CategoryOut]:
    return await service.list(params, search, parent_id)


@router.get("/tree")
async def get_category_tree(service: ServiceDep) -> CategoryTree:
    return await service.tree()


@router.get("/{category_id}")
async def get_category(category_id: int, service: ServiceDep) -> CategoryDetail:
    return await service.get(category_id)


# ---------- Admin ----------
@router.post("/create", status_code=status.HTTP_201_CREATED, dependencies=admin_only)
async def create_category(data: CategoryCreate, service: ServiceDep) -> CategoryOut:
    return await service.create(data)


@router.patch("/{category_id}", dependencies=admin_only)
async def update_category(
    category_id: int, data: CategoryUpdate, service: ServiceDep
) -> CategoryOut:
    return await service.update(category_id, data)


@router.put("/{category_id}/image", dependencies=admin_only)
async def upload_category_image(
    category_id: int, file: UploadFile, service: ServiceDep, background: BackgroundTasks
) -> CategoryOut:
    category, old_image = await service.set_image(category_id, file)
    if old_image:
        # Small in-process job. Heavy or important work goes to Celery.
        background.add_task(delete_file, old_image)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin_only)
async def delete_category(
    category_id: int, service: ServiceDep, background: BackgroundTasks
) -> None:
    if image := await service.delete(category_id):
        background.add_task(delete_file, image)
