from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.uploaded_file import UploadedFile
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.language import LanguageResult
from app.services.language_id import detect_language_for_file

router = APIRouter(prefix="/api/language", tags=["language"])


@router.get("/{file_id}", response_model=LanguageResult)
def get_file_language(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LanguageResult:
    """Detect and return the primary language for an uploaded file."""
    uploaded_file = db.get(UploadedFile, file_id)
    if uploaded_file is None:
        raise HTTPException(status_code=404, detail="File not found")
    result = detect_language_for_file(uploaded_file.storage_path, uploaded_file.modality)
    return LanguageResult(
        file_id=file_id,
        language=result["language"],
        confidence=result["confidence"],
    )
