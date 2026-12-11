from collections.abc import Sequence

from sqlalchemy import select

from src.apps.content.models import ContentKind, ContentPage
from src.apps.content.schemas import AdminPageIn, AdminPageUpdate, PageOut
from src.common.repository import BaseRepository
from src.core.database import SessionDep
from src.core.exceptions import NotFoundError


class ContentRepository(BaseRepository[ContentPage]):
    model = ContentPage

    async def list(self, kind: ContentKind | None = None) -> Sequence[ContentPage]:
        query = select(ContentPage).order_by(ContentPage.kind, ContentPage.position, ContentPage.id)
        if kind:
            query = query.where(ContentPage.kind == kind)
        return (await self.session.scalars(query)).all()


class ContentService:
    def __init__(self, session: SessionDep) -> None:
        self.session = session
        self.pages = ContentRepository(session)

    async def read(self, kind: ContentKind, language: str) -> Sequence[PageOut]:
        return [
            PageOut(id=page.id, title=page.title[language], body=page.body[language])
            for page in await self.pages.list(kind)
        ]

    async def list(self) -> Sequence[ContentPage]:
        return await self.pages.list()

    async def create(self, data: AdminPageIn) -> ContentPage:
        page = await self.pages.create(**data.model_dump())
        await self.session.commit()
        return page

    async def update(self, page_id: int, data: AdminPageUpdate) -> ContentPage:
        page = await self.pages.update(await self._get(page_id), data.changes())
        await self.session.commit()
        return page

    async def delete(self, page_id: int) -> None:
        await self.pages.delete(await self._get(page_id))
        await self.session.commit()

    async def _get(self, page_id: int) -> ContentPage:
        page = await self.pages.get(page_id)
        if page is None:
            raise NotFoundError("Page not found")
        return page
