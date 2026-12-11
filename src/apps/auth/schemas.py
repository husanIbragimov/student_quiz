from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, EmailStr, StringConstraints

from src.common.schemas import PatchSchema, Schema

Email = Annotated[EmailStr, AfterValidator(str.lower)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]


# ---------- Auth ----------
class RegisterIn(Schema):
    email: Email
    password: Password
    full_name: FullName


class LoginIn(Schema):
    email: Email
    password: Annotated[str, StringConstraints(max_length=128)]


class GoogleLoginIn(Schema):
    id_token: str


class RefreshIn(Schema):
    refresh_token: str


class EmailIn(Schema):
    email: Email


class TokenIn(Schema):
    token: str


class ResetPasswordIn(Schema):
    token: str
    new_password: Password


class ChangePasswordIn(Schema):
    old_password: Annotated[str, StringConstraints(max_length=128)]
    new_password: Password


class TokenPair(Schema):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


# ---------- Users ----------
class UserOut(Schema):
    id: int
    email: str
    full_name: str
    is_active: bool
    is_verified: bool
    is_superuser: bool
    created_at: datetime


class UserCreate(Schema):
    email: Email
    password: Password
    full_name: FullName
    is_superuser: bool = False


# In PATCH schemas None means "not sent"; an explicit null is rejected with 422.
class ProfileUpdate(PatchSchema):
    full_name: FullName = None


class UserUpdate(PatchSchema):
    full_name: FullName = None
    is_active: bool = None
    is_superuser: bool = None
