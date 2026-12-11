from typing import Annotated

from pydantic import AfterValidator, StringConstraints

from src.apps.content.models import ContentKind
from src.apps.quiz.schemas import check_text
from src.common.schemas import PatchSchema, Schema

Text = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000),
    AfterValidator(check_text),
]


class Translations(Schema):
    uz: Text
    ru: Text
    en: Text


class PageOut(Schema):
    """A page in the reader's language."""

    id: int
    title: str
    body: str


class AdminPageIn(Schema):
    kind: ContentKind
    position: int = 0
    title: Translations
    body: Translations


class AdminPageUpdate(PatchSchema):
    position: int = None
    title: Translations = None
    body: Translations = None


class AdminPageOut(AdminPageIn):
    id: int
