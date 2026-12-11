import asyncio
import io
import re

import pytest
from fastapi import UploadFile

from src.apps.file.schemas import Folder
from src.apps.file.service import FileService
from src.core.config import settings
from src.core.database import session_factory
from src.models import File
from tests.conftest import auth_header

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def saved_files() -> list:
    return [path for path in settings.MEDIA_DIR.rglob("*") if path.is_file()]


@pytest.fixture
def upload(client, user):
    async def send(name="rasm.png", content=PNG, folder="images"):
        return await client.post(
            "/file/upload",
            files={"file": (name, content)},
            data={"folder": folder},
            headers=auth_header(user),
        )

    return send


async def test_upload(upload, user):
    response = await upload("Mening rasmim.PNG")
    assert response.status_code == 201
    body = response.json()
    assert re.fullmatch(r"/media/images/\d{8}_\d{6}_\d{6}\.png", body["path"])
    assert (body["original_name"], body["size"]) == ("Mening rasmim.PNG", len(PNG))

    path = body["path"].removeprefix("/media/")
    assert (settings.MEDIA_DIR / path).read_bytes() == PNG
    async with session_factory() as session:
        row = await session.get(File, body["id"])
    assert (row.path, row.uploaded_by_id) == (path, user.id)


async def test_parallel_uploads_get_different_names(upload):
    responses = await asyncio.gather(*[upload() for _ in range(10)])
    assert len({r.json()["path"] for r in responses}) == 10
    assert len(saved_files()) == 10


@pytest.mark.parametrize(
    ("name", "content", "folder", "code"),
    [
        ("a.html", b"<script>", "images", "invalid_file"),
        ("a.png", b"<script>", "images", "invalid_file"),
        ("a.pdf", b"%PDF-1.7", "images", "invalid_file"),
        ("a", PNG, "images", "invalid_file"),
        ("a.png", PNG, "../../src", "invalid_input"),
    ],
)
async def test_bad_files_are_rejected(upload, name, content, folder, code):
    response = await upload(name, content, folder)
    assert (response.status_code, response.json()["code"]) == (422, code)
    assert saved_files() == []


async def test_big_file_is_rejected(upload, monkeypatch):
    monkeypatch.setattr(settings, "MAX_FILE_MB", 1)
    response = await upload(content=PNG + b"0" * 1024 * 1024)
    assert (response.status_code, response.json()["code"]) == (422, "invalid_file")


async def test_login_is_required(client):
    response = await client.post(
        "/file/upload", files={"file": ("a.png", PNG)}, data={"folder": "images"}
    )
    assert response.status_code == 401


async def test_no_file_left_when_database_fails(client, user, monkeypatch):
    class BrokenRepository:
        def __init__(self, session): ...

        async def create(self, **values):
            raise RuntimeError

    monkeypatch.setattr("src.apps.file.service.FileRepository", BrokenRepository)
    async with session_factory() as session:
        with pytest.raises(RuntimeError):
            file = UploadFile(io.BytesIO(PNG), filename="a.png", size=len(PNG))
            await FileService(session).upload(file, Folder.IMAGES, user)
    assert saved_files() == []
