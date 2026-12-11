from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel, ConfigDict


class Schema(BaseModel):
    """Base of every schema; can be built from an ORM object."""

    model_config = ConfigDict(from_attributes=True)


class PatchSchema(Schema):
    """Base of PATCH bodies: only the fields the client sent are changed."""

    def changes(self) -> dict:
        return self.model_dump(exclude_unset=True)


class Page[T](Schema):
    items: list[T]
    total: int
    page: int
    size: int


class PageParams:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1, le=10_000)] = 1,
        size: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> None:
        self.page = page
        self.size = size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


PageDep = Annotated[PageParams, Depends()]
SearchDep = Annotated[str | None, Query(max_length=100)]
