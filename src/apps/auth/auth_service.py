from src.apps.auth.exceptions import (
    EmailNotVerifiedError,
    EmailTakenError,
    InvalidCredentialsError,
    UserInactiveError,
)
from src.apps.auth.models import User
from src.apps.auth.repository import UserRepository
from src.apps.auth.schemas import RegisterIn, TokenPair
from src.core.config import settings
from src.core.database import SessionDep
from src.core.redis import redis_client
from src.integrations.google.client import google_client
from src.services.email import queue_email
from src.services.jwt import InvalidTokenError, TokenType, jwt_service
from src.services.password import hash_password, verify_password


class AuthService:
    def __init__(self, session: SessionDep) -> None:
        self.session = session
        self.users = UserRepository(session)

    # ---------- Sign up and sign in ----------
    async def register(self, data: RegisterIn) -> User:
        if await self.users.exists(email=data.email):
            raise EmailTakenError
        user = await self.users.create(
            email=data.email,
            full_name=data.full_name,
            hashed_password=await hash_password(data.password),
        )
        await self.session.commit()
        await self._send_verification(user)
        return user

    async def login(self, email: str, password: str) -> TokenPair:
        user = await self.users.get_by(email=email)
        # Hashing is slow: give the connection back to the pool meanwhile.
        await self.session.commit()
        if not await verify_password(password, user.hashed_password if user else None):
            raise InvalidCredentialsError
        return await self._sign_in(user)

    async def login_with_google(self, id_token: str) -> TokenPair:
        google_user = await google_client.verify_id_token(id_token)
        email = google_user.email.lower()

        user = await self.users.get_by(google_id=google_user.google_id)
        if user is None:
            user = await self.users.get_by(email=email)
            if user is None:
                user = await self.users.create(email=email, full_name=google_user.full_name)
            elif not user.is_verified:
                # Someone else may have registered this email: drop their password and tokens.
                user.hashed_password = None
                user.token_version += 1
            user.google_id = google_user.google_id
            user.is_verified = True
            await self.session.commit()
        return await self._sign_in(user)

    # ---------- Tokens ----------
    async def refresh(self, refresh_token: str) -> TokenPair:
        payload = jwt_service.decode(refresh_token, TokenType.REFRESH)
        # GETDEL is atomic: a refresh token works exactly once.
        if not await redis_client.getdel(self._refresh_key(payload)):
            raise InvalidTokenError
        return await self._sign_in(await self._get_token_owner(payload))

    async def logout(self, refresh_token: str) -> None:
        payload = jwt_service.decode(refresh_token, TokenType.REFRESH)
        await redis_client.delete(self._refresh_key(payload))

    async def authenticate(self, access_token: str) -> User:
        """Returns the owner of an access token."""
        payload = jwt_service.decode(access_token, TokenType.ACCESS)
        user = await self._get_token_owner(payload)
        if not user.is_active:
            raise UserInactiveError
        return user

    # ---------- Email and password ----------
    async def verify_email(self, token: str) -> None:
        payload = jwt_service.decode(token, TokenType.VERIFY_EMAIL)
        user = await self._get_token_owner(payload)
        user.is_verified = True
        await self.session.commit()

    async def resend_verification(self, email: str) -> None:
        user = await self.users.get_by(email=email)
        if user and user.is_active and not user.is_verified:
            await self._send_verification(user)

    async def forgot_password(self, email: str) -> None:
        # Silent for unknown emails: the answer must not reveal who is registered.
        user = await self.users.get_by(email=email)
        if user and user.is_active:
            token = jwt_service.create(TokenType.RESET_PASSWORD, user.id, user.token_version)
            await queue_email(
                user.email,
                "Reset your password",
                "reset_password.html",
                full_name=user.full_name,
                link=f"{settings.FRONTEND_URL}/reset-password?token={token}",
            )

    async def reset_password(self, token: str, new_password: str) -> None:
        payload = jwt_service.decode(token, TokenType.RESET_PASSWORD)
        user = await self._get_token_owner(payload)
        await self._set_password(user, new_password)
        user.is_verified = True  # the link came from their inbox
        await self.session.commit()

    async def change_password(self, user: User, old_password: str, new_password: str) -> TokenPair:
        if not await verify_password(old_password, user.hashed_password):
            raise InvalidCredentialsError
        await self._set_password(user, new_password)
        await self.session.commit()
        return await self._sign_in(user)

    # ---------- Helpers ----------
    async def _sign_in(self, user: User) -> TokenPair:
        if not user.is_active:
            raise UserInactiveError
        if not user.is_verified:
            raise EmailNotVerifiedError
        access = jwt_service.create(TokenType.ACCESS, user.id, user.token_version)
        refresh = jwt_service.create(TokenType.REFRESH, user.id, user.token_version)
        payload = jwt_service.decode(refresh, TokenType.REFRESH)
        ttl = jwt_service.lifetimes[TokenType.REFRESH]
        await redis_client.set(self._refresh_key(payload), user.id, ex=ttl)
        return TokenPair(access_token=access, refresh_token=refresh)

    async def _get_token_owner(self, payload: dict) -> User:
        user = await self.users.get(int(payload["sub"]))
        if user is None or user.token_version != payload["ver"]:
            raise InvalidTokenError
        return user

    async def _set_password(self, user: User, password: str) -> None:
        user.hashed_password = await hash_password(password)
        user.token_version += 1  # sign out everywhere

    async def _send_verification(self, user: User) -> None:
        token = jwt_service.create(TokenType.VERIFY_EMAIL, user.id, user.token_version)
        await queue_email(
            user.email,
            "Confirm your email",
            "verify_email.html",
            full_name=user.full_name,
            link=f"{settings.FRONTEND_URL}/verify-email?token={token}",
        )

    @staticmethod
    def _refresh_key(payload: dict) -> str:
        return f"refresh:{payload['jti']}"
