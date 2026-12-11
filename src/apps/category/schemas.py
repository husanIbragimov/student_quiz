from datetime import datetime
from typing import Annotated

from pydantic import StringConstraints

from src.common.schemas import PatchSchema, Schema

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Slug = Annotated[str, StringConstraints(pattern=r"^[\w-]+$", max_length=170)]
Description = Annotated[str, StringConstraints(max_length=5000)]


class CategoryCreate(Schema):
    name: Name
    slug: Slug | None = None  # made from the name when empty
    description: Description = ""
    parent_id: int | None = None


class CategoryUpdate(PatchSchema):
    name: Name = None
    slug: Slug = None
    description: Description = None
    parent_id: int | None = None  # null moves the category to the top level


class CategoryOut(Schema):
    id: int
    name: str
    slug: str
    description: str
    image_url: str | None
    parent_id: int | None
    created_at: datetime
    updated_at: datetime


class CategoryDetail(CategoryOut):
    children: list[CategoryOut]


class CategoryNode(Schema):
    id: int
    name: str
    slug: str
    children: list["CategoryNode"] = []


class CategoryTree(Schema):
    items: list[CategoryNode]
