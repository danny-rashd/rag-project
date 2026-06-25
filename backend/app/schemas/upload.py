from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import FileStatus, Modality


class UploadedFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    modality: Modality
    size_bytes: int
    status: FileStatus
    uploaded_at: datetime
