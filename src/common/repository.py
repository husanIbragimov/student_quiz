from collections.abc import Sequence
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.common.models import BaseModel
from src.common.schemas import PageParams


class BaseRepository[M: BaseModel]:
    """Queries every app needs. A repository never commits: the service does."""

    model: type[M]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, id: int) -> M | None:
        return await self.session.get(self.model, id)

    async def get_by(self, **filters: Any) -> M | None:
        return await self.session.scalar(select(self.model).filter_by(**filters))

    async def exists(self, **filters: Any) -> bool:
        query = select(select(self.model.id).filter_by(**filters).exists())
        return bool(await self.session.scalar(query))

    async def paginate(self, query: Select, params: PageParams) -> tuple[Sequence[M], int]:
        total_query = select(func.count()).select_from(query.order_by(None).subquery())
        total = await self.session.scalar(total_query) or 0
        if params.offset >= total:
            return [], total
        rows = await self.session.scalars(query.offset(params.offset).limit(params.size))
        return rows.all(), total

    async def create(self, **values: Any) -> M:
        obj = self.model(**values)
        self.session.add(obj)
        await self.session.flush()
        return obj

    async def update(self, obj: M, values: dict[str, Any]) -> M:
        for field, value in values.items():
            setattr(obj, field, value)
        await self.session.flush()
        return obj

    async def delete(self, obj: M) -> None:
        await self.session.delete(obj)
        await self.session.flush()
