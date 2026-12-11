from fastapi import UploadFile

from src.apps.auth.models import User
from src.apps.file.models import File
from src.apps.file.repository import FileRepository
from src.apps.file.schemas import Folder
from src.core.config import settings
from src.core.database import SessionDep
from src.services.storage import DOCUMENT_TYPES, IMAGE_TYPES, delete_file, save_file

# What may be uploaded to each folder. A new folder is added here and in Folder.
ALLOWED_TYPES = {
    Folder.IMAGES: IMAGE_TYPES,
    Folder.AVATARS: IMAGE_TYPES,
    Folder.DOCUMENTS: DOCUMENT_TYPES,
}


class FileService:
    def __init__(self, session: SessionDep) -> None:
        self.session = session
        self.files = FileRepository(session)

    async def upload(self, file: UploadFile, folder: Folder, user: User) -> File:
        path = await save_file(file, folder, ALLOWED_TYPES[folder], settings.MAX_FILE_MB)
        try:
            saved = await self.files.create(
                path=path,
                original_name=(file.filename or "").replace("\x00", "")[:255],
                size=file.size,
                uploaded_by_id=user.id,
            )
            await self.session.commit()
        except Exception:
            delete_file(path)  # no row in the database, no file on disk
            raise
        return saved
