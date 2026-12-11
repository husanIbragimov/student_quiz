import jwt

from src.core.config import settings
from src.core.exceptions import IntegrationError, UnauthorizedError
from src.integrations.google.schemas import GoogleKeys, GoogleUser
from src.integrations.http import BaseClient
from src.services.cache import Cache

ISSUERS = ["https://accounts.google.com", "accounts.google.com"]


class InvalidGoogleTokenError(UnauthorizedError):
    code, message = "invalid_google_token", "Google token is invalid or expired"


class GoogleClient(BaseClient):
    """Checks the ID token that the "Sign in with Google" button gives to the frontend.

    Usage: user = await google_client.verify_id_token(id_token)
    """

    base_url = "https://www.googleapis.com"
    cache = Cache("google", ttl=3600)

    async def verify_id_token(self, id_token: str) -> GoogleUser:
        if not settings.GOOGLE_CLIENT_ID:
            raise IntegrationError("Google auth is not configured")
        try:
            key_id = jwt.get_unverified_header(id_token).get("kid")
            payload = jwt.decode(
                id_token,
                await self._get_key(key_id),
                algorithms=["RS256"],
                audience=settings.GOOGLE_CLIENT_ID,
                issuer=ISSUERS,
                leeway=10,
                options={"require": ["exp", "iat", "sub", "email"]},
            )
        except jwt.PyJWTError as exc:
            raise InvalidGoogleTokenError from exc
        if payload.get("email_verified") is not True:
            raise InvalidGoogleTokenError("Google email is not verified")

        return GoogleUser(
            google_id=payload["sub"],
            email=payload["email"],
            full_name=payload.get("name", ""),
        )

    async def _get_key(self, key_id: str | None) -> jwt.PyJWK:
        # Google publishes new keys well before using them, so an hour of caching is safe.
        certs = await self.cache.get_or_set("certs", GoogleKeys, self._load_keys)
        for key in certs.keys:
            if key.get("kid") == key_id:
                return jwt.PyJWK(key)
        raise InvalidGoogleTokenError

    async def _load_keys(self) -> GoogleKeys:
        return GoogleKeys.model_validate(await self.request("GET", "/oauth2/v3/certs"))


google_client = GoogleClient()
