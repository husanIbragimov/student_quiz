"""Creates an admin: python -m src.create_superuser"""

import asyncio
from getpass import getpass

from src.apps.auth.schemas import UserCreate
from src.apps.auth.user_service import UserService
from src.core.database import engine, session_factory


async def create(data: UserCreate) -> None:
    async with session_factory() as session:
        user = await UserService(session).create(data)
    await engine.dispose()
    print(f"Superuser {user.email} created")


if __name__ == "__main__":
    data = UserCreate(
        email=input("Email: "),
        full_name=input("Full name: "),
        password=getpass("Password: "),
        is_superuser=True,
    )
    asyncio.run(create(data))
