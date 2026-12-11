"""Makes a Telegram user an admin: python -m src.make_admin <telegram id>"""

import asyncio
import sys

from src.apps.auth.repository import UserRepository
from src.core.database import engine, session_factory


async def main(telegram_id: int) -> None:
    async with session_factory() as session:
        user = await UserRepository(session).get_by(telegram_id=telegram_id)
        if user is not None:
            user.is_superuser = True
            await session.commit()
    await engine.dispose()
    if user is None:
        sys.exit("No such user: they must open the bot first")
    print(f"{user.full_name} is an admin now")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit("Usage: python -m src.make_admin <telegram id>")
    asyncio.run(main(int(sys.argv[1])))
