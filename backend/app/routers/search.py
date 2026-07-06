import os
import tempfile
from pathlib import Path

import cv2
import numpy as np
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.search import TextSearchRequest
from app.services.search import (
    search_audio,
    search_faces,
    search_keyword,
    search_text,
    search_video_frames,
    search_voiceprints,
)

router = APIRouter(prefix="/api/search", tags=["search"])


@router.post("/text")
def text_search(
    req: TextSearchRequest,
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Semantic search across ingested document chunks."""
    return search_text(req.query, req.top_k)


@router.post("/audio")
def audio_search(
    req: TextSearchRequest,
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Semantic search across audio transcript segments."""
    return search_audio(req.query, req.top_k)


@router.post("/video")
def video_search(
    req: TextSearchRequest,
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Natural-language visual search across ingested video frames."""
    return search_video_frames(req.query, req.top_k)


@router.post("/faces")
async def face_search(
    file: UploadFile,
    top_k: int = Form(default=10),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Visual similarity search for faces using an uploaded query image."""
    content = await file.read()
    nparr = np.frombuffer(content, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="Cannot decode uploaded image")
    return search_faces(image, top_k)


@router.post("/voiceprints")
async def voiceprint_search(
    file: UploadFile,
    top_k: int = Form(default=10),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Speaker similarity search using an uploaded query audio clip."""
    suffix = Path(file.filename).suffix if file.filename else ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name
    try:
        return search_voiceprints(tmp_path, top_k)
    finally:
        os.unlink(tmp_path)


@router.get("/keyword")
def keyword_search(
    q: str,
    top_k: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Case-insensitive keyword search across file names and extracted entities."""
    return search_keyword(db, q, top_k)
