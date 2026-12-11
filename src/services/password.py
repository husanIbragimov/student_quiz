import asyncio

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()  # Argon2
_dummy_hash = _hasher.hash("dummy")


async def hash_password(password: str) -> str:
    # Hashing is slow on purpose; a thread keeps the event loop free.
    return await asyncio.to_thread(_hasher.hash, password)


async def verify_password(password: str, hashed: str | None) -> bool:
    """With no hash it still does the work, so timing does not reveal unknown emails."""
    matches = await asyncio.to_thread(_hasher.verify, password, hashed or _dummy_hash)
    return matches and hashed is not None
