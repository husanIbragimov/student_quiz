import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import parse_qsl

from src.core.exceptions import UnauthorizedError

MAX_AGE = timedelta(hours=1)


class InvalidInitDataError(UnauthorizedError):
    code, message = "invalid_init_data", "Open the app from Telegram again"


@dataclass(frozen=True)
class InitData:
    telegram_id: int
    full_name: str
    username: str | None
    language_code: str | None
    start_param: str | None


def verify_init_data(init_data: str, bot_token: str, now: datetime) -> InitData:
    """Checks that initData was signed by Telegram for our bot.

    https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
    """
    if not bot_token:
        raise InvalidInitDataError
    try:
        fields = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
        received = fields.pop("hash")
        lines = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
        secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
        expected = hmac.new(secret, lines.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(received.encode(), expected.encode()):
            raise InvalidInitDataError
        if now.timestamp() - int(fields["auth_date"]) > MAX_AGE.total_seconds():
            raise InvalidInitDataError
        user = json.loads(fields["user"])
        full_name = f"{user['first_name']} {user.get('last_name', '')}".strip()
        return InitData(
            telegram_id=int(user["id"]),
            full_name=full_name[:150],
            username=user.get("username"),
            language_code=user.get("language_code"),
            start_param=fields.get("start_param"),
        )
    except (ValueError, KeyError) as exc:
        raise InvalidInitDataError from exc
