from src.apps.file.models import File
from src.common.repository import BaseRepository


class FileRepository(BaseRepository[File]):
    model = File
