from pydantic import BaseModel, EmailStr


class GoogleUser(BaseModel):
    google_id: str
    email: EmailStr
    full_name: str


class GoogleKeys(BaseModel):
    """Public keys Google signs its tokens with."""

    keys: list[dict]
