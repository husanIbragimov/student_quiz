from fastapi import UploadFile

from src.apps.category.exceptions import (
    CategoryCycleError,
    CategoryHasChildrenError,
    CategoryNotFoundError,
    ParentNotFoundError,
    SlugTakenError,
)
from src.apps.category.models import Category
from src.apps.category.repository import CategoryRepository
from src.apps.category.schemas import (
    CategoryCreate,
    CategoryDetail,
    CategoryNode,
    CategoryOut,
    CategoryTree,
    CategoryUpdate,
)
from src.common.schemas import Page, PageParams
from src.common.utils import slugify
from src.core.config import settings
from src.core.database import SessionDep
from src.services.cache import Cache
from src.services.storage import IMAGE_TYPES, save_file

cache = Cache("category", ttl=300)


class CategoryService:
    def __init__(self, session: SessionDep) -> None:
        self.session = session
        self.categories = CategoryRepository(session)

    # ---------- Read (cached) ----------
    async def list(
        self, params: PageParams, search: str | None, parent_id: int | None
    ) -> Page[CategoryOut]:
        async def load() -> Page[CategoryOut]:
            items, total = await self.categories.list(params, search, parent_id)
            return Page[CategoryOut](items=items, total=total, page=params.page, size=params.size)

        if search:  # endless variety of keys, so it is not cached
            return await load()
        key = f"list:{params.page}:{params.size}:{parent_id}"
        return await cache.get_or_set(key, Page[CategoryOut], load)

    async def tree(self) -> CategoryTree:
        return await cache.get_or_set("tree", CategoryTree, self._load_tree)

    async def get(self, category_id: int) -> CategoryDetail:
        async def load() -> CategoryDetail:
            category = await self.categories.get_with_children(category_id)
            if category is None:
                raise CategoryNotFoundError
            return CategoryDetail.model_validate(category)

        return await cache.get_or_set(f"detail:{category_id}", CategoryDetail, load)

    # ---------- Write ----------
    async def create(self, data: CategoryCreate) -> Category:
        values = data.model_dump()
        values["slug"] = data.slug or slugify(data.name)
        await self._check_slug(values["slug"])
        await self._check_parent(data.parent_id)

        category = await self.categories.create(**values)
        await self._save()
        return category

    async def update(self, category_id: int, data: CategoryUpdate) -> Category:
        category = await self._get(category_id)
        changes = data.changes()
        if changes.get("slug", category.slug) != category.slug:
            await self._check_slug(changes["slug"])
        if changes.get("parent_id") is not None:
            await self._check_parent(changes["parent_id"])
            if await self.categories.is_inside(changes["parent_id"], category.id):
                raise CategoryCycleError

        await self.categories.update(category, changes)
        await self._save()
        return category

    async def set_image(self, category_id: int, file: UploadFile) -> tuple[Category, str | None]:
        """Returns the category and the path of the replaced image."""
        category = await self._get(category_id)
        old_image = category.image
        category.image = await save_file(file, "categories", IMAGE_TYPES, settings.MAX_IMAGE_MB)
        await self._save()
        return category, old_image

    async def delete(self, category_id: int) -> str | None:
        """Returns the path of the image that is no longer needed."""
        category = await self._get(category_id)
        if await self.categories.exists(parent_id=category_id):
            raise CategoryHasChildrenError
        await self.categories.delete(category)
        await self._save()
        return category.image

    # ---------- Helpers ----------
    async def _save(self) -> None:
        await self.session.commit()
        await cache.clear()

    async def _get(self, category_id: int) -> Category:
        category = await self.categories.get(category_id)
        if category is None:
            raise CategoryNotFoundError
        return category

    async def _check_slug(self, slug: str) -> None:
        if await self.categories.exists(slug=slug):
            raise SlugTakenError

    async def _check_parent(self, parent_id: int | None) -> None:
        if parent_id is not None and not await self.categories.exists(id=parent_id):
            raise ParentNotFoundError

    async def _load_tree(self) -> CategoryTree:
        rows = await self.categories.get_tree_rows()
        nodes = {row.id: CategoryNode.model_validate(row) for row in rows}
        roots = []
        for row in rows:
            siblings = nodes[row.parent_id].children if row.parent_id else roots
            siblings.append(nodes[row.id])
        return CategoryTree(items=roots)
