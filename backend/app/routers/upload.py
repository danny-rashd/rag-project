from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.uploaded_file import UploadedFile
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.upload import UploadedFileOut
from app.services.ingestion import (
    FileTooLargeError,
    UnsupportedFileTypeError,
    ingest_upload,
    list_uploaded_files,
)
from app.workers.pipeline import process_uploaded_file

router = APIRouter(prefix="/api/uploads", tags=["uploads"])


@router.post("", response_model=UploadedFileOut, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UploadedFile:
    content = await file.read()
    try:
        uploaded = ingest_upload(db, filename=file.filename, content=content)
    except UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)
        ) from exc
    background_tasks.add_task(process_uploaded_file, uploaded.id)
    return uploaded


@router.get("", response_model=list[UploadedFileOut])
def list_uploads(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[UploadedFile]:
    return list_uploaded_files(db)
