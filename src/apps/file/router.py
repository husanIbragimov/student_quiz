from typing import Annotated

from fastapi import APIRouter, Depends, Form, UploadFile, status

from src.apps.auth.dependencies import CurrentUser
from src.apps.file.schemas import FileOut, Folder
from src.apps.file.service import FileService
from src.common.rate_limit import RateLimit

router = APIRouter(prefix="/file", tags=["file"])

ServiceDep = Annotated[FileService, Depends()]


@router.post(
    "/upload",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RateLimit(times=30, seconds=60))],
)
async def upload_file(
    file: UploadFile, folder: Annotated[Folder, Form()], user: CurrentUser, service: ServiceDep
) -> FileOut:
    return await service.upload(file, folder, user)
