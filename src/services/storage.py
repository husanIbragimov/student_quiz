import asyncio
import shutil
from pathlib import Path
from typing import BinaryIO

from fastapi import UploadFile

from src.common.utils import utcnow
from src.core.config import settings
from src.core.exceptions import AppError

# Extension -> first bytes of a real file of that type.
IMAGE_TYPES = {
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".webp": b"RIFF",
}
DOCUMENT_TYPES = {
    ".pdf": b"%PDF-",
    ".docx": b"PK\x03\x04",
    ".xlsx": b"PK\x03\x04",
}
# What AI can make a quiz from.
GENERATION_TYPES = DOCUMENT_TYPES | {".pptx": b"PK\x03\x04"}


class InvalidFileError(AppError):
    status_code, code = 422, "invalid_file"


async def save_file(
    file: UploadFile,
    folder: str,
    allowed_types: dict[str, bytes],
    max_mb: int,
    root: Path | None = None,
) -> str:
    """Saves the file as <root>/<folder>/<upload time>.<ext> and returns its path inside root.

    The root is media/, which everyone can read, unless another one is given.
    """
    if (file.size or 0) > max_mb * 1024 * 1024:
        raise InvalidFileError(f"File must be smaller than {max_mb} MB")

    extension = Path(file.filename or "").suffix.lower()
    if extension not in allowed_types:
        raise InvalidFileError(f"Allowed file types: {', '.join(allowed_types)}")
    # The name can lie, so the content is checked too.
    if not (await file.read(16)).startswith(allowed_types[extension]):
        raise InvalidFileError(f"This is not a real {extension} file")
    await file.seek(0)

    # Disk I/O is blocking, so it runs in a thread.
    return await asyncio.to_thread(_write, file.file, root or settings.MEDIA_DIR, folder, extension)


def _write(source: BinaryIO, root: Path, folder: str, extension: str) -> str:
    (root / folder).mkdir(parents=True, exist_ok=True)
    while True:
        path = f"{folder}/{utcnow():%Y%m%d_%H%M%S_%f}{extension}"
        try:
            # "x" never overwrites: on a name clash the next microsecond is tried.
            with open(root / path, "xb") as target:
                shutil.copyfileobj(source, target)
            return path
        except FileExistsError:
            continue


def delete_file(path: str, root: Path | None = None) -> None:
    Path(root or settings.MEDIA_DIR, path).unlink(missing_ok=True)
