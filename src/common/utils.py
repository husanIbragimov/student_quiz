import re
import unicodedata
from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC)


def slugify(text: str) -> str:
    """'Katta bo‘lim' -> 'katta-bolim'. Non-Latin letters are kept."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"['‘’ʻʼ`]", "", text)
    return re.sub(r"[\W_]+", "-", text).strip("-")
