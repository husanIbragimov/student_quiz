import re
import secrets
import string
from dataclasses import dataclass

from src.core.config import settings

CODE_ALPHABET = string.ascii_letters + string.digits
REFERRAL_CODE_LENGTH = 8
QUIZ_CODE_LENGTH = 10

# r_<referral code> is an invitation, t_<quiz code>_<referral code> a shared quiz.
_INVITE = re.compile(rf"r_([A-Za-z0-9]{{{REFERRAL_CODE_LENGTH}}})")
_QUIZ = re.compile(
    rf"t_([A-Za-z0-9]{{{QUIZ_CODE_LENGTH}}})(?:_([A-Za-z0-9]{{{REFERRAL_CODE_LENGTH}}}))?"
)


@dataclass(frozen=True)
class StartParam:
    quiz_code: str | None = None
    referral_code: str | None = None


def parse_start_param(value: str | None) -> StartParam:
    """Reads the `startapp` part of a bot link. Anything unknown is ignored."""
    if match := _INVITE.fullmatch(value or ""):
        return StartParam(referral_code=match[1])
    if match := _QUIZ.fullmatch(value or ""):
        return StartParam(quiz_code=match[1], referral_code=match[2])
    return StartParam()


def generate_code(length: int) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def generate_referral_code() -> str:
    return generate_code(REFERRAL_CODE_LENGTH)


def app_link(start_param: str) -> str:
    """Opens the Mini App inside Telegram."""
    return f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}?startapp={start_param}"
