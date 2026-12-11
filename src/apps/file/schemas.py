from datetime import datetime
from enum import StrEnum

from pydantic import Field

from src.common.schemas import Schema


class Folder(StrEnum):
    """Folders inside media/ a client may upload to."""

    IMAGES = "images"
    AVATARS = "avatars"
    DOCUMENTS = "documents"


class FileOut(Schema):
    id: int
    path: str = Field(validation_alias="url", examples=["/media/images/20261211_113305_123456.png"])
    original_name: str
    size: int
    created_at: datetime
