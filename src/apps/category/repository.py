from collections.abc import Sequence

from sqlalchemy import Row, select
from sqlalchemy.orm import selectinload

from src.apps.category.models import Category
from src.common.repository import BaseRepository
from src.common.schemas import PageParams


class CategoryRepository(BaseRepository[Category]):
    model = Category

    async def list(
        self, params: PageParams, search: str | None = None, parent_id: int | None = None
    ) -> tuple[Sequence[Category], int]:
        query = select(Category).order_by(Category.name, Category.id)
        if search:
            query = query.where(Category.name.icontains(search, autoescape=True))
        if parent_id is not None:
            query = query.where(Category.parent_id == parent_id)
        return await self.paginate(query, params)

    async def get_with_children(self, category_id: int) -> Category | None:
        # Two queries however many children there are.
        query = (
            select(Category)
            .where(Category.id == category_id)
            .options(selectinload(Category.children))
        )
        return await self.session.scalar(query)

    async def get_tree_rows(self) -> Sequence[Row]:
        # Only the columns the tree needs, without building ORM objects.
        query = select(Category.id, Category.name, Category.slug, Category.parent_id)
        return (await self.session.execute(query.order_by(Category.name, Category.id))).all()

    async def is_inside(self, category_id: int, ancestor_id: int) -> bool:
        """True if `category_id` is `ancestor_id` itself or lies somewhere under it."""
        parents = (select(Category.id, Category.parent_id).where(Category.id == category_id)).cte(
            "parents", recursive=True
        )
        parents = parents.union(
            select(Category.id, Category.parent_id).join(
                parents, Category.id == parents.c.parent_id
            )
        )
        query = select(select(parents.c.id).where(parents.c.id == ancestor_id).exists())
        return bool(await self.session.scalar(query))
