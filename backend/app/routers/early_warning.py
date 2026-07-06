from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import AlertStatus
from app.models.user import User
from app.routers.auth import get_current_user
from app.services.early_warning import (
    deactivate_watchlist_entry,
    dismiss_alert,
    list_alerts,
    list_watchlist,
    register_face,
    register_keyword,
    register_voiceprint,
)

router = APIRouter(prefix="/api/early-warning", tags=["early-warning"])


class KeywordWatchRequest(BaseModel):
    label: str
    keyword: str


class FaceWatchRequest(BaseModel):
    label: str
    qdrant_point_id: str
    person_id: int | None = None


class VoiceprintWatchRequest(BaseModel):
    label: str
    qdrant_point_id: str
    person_id: int | None = None


@router.post("/watchlist/keyword", status_code=201)
def add_keyword_watchlist(
    req: KeywordWatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Register a keyword to watch for in transcripts and documents."""
    entry = register_keyword(db, req.label, req.keyword)
    return {"id": entry.id, "label": entry.label, "keyword": entry.keyword}


@router.post("/watchlist/face", status_code=201)
def add_face_watchlist(
    req: FaceWatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Register a face (by Qdrant point ID) as a watchlist entry."""
    entry = register_face(db, req.label, req.qdrant_point_id, req.person_id)
    return {"id": entry.id, "label": entry.label, "qdrant_point_id": entry.qdrant_point_id}


@router.post("/watchlist/voiceprint", status_code=201)
def add_voiceprint_watchlist(
    req: VoiceprintWatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Register a voice-print (by Qdrant point ID) as a watchlist entry."""
    entry = register_voiceprint(db, req.label, req.qdrant_point_id, req.person_id)
    return {"id": entry.id, "label": entry.label, "qdrant_point_id": entry.qdrant_point_id}


@router.get("/watchlist")
def get_watchlist(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Return all watchlist entries (including inactive)."""
    entries = list_watchlist(db)
    return [
        {
            "id": e.id,
            "watch_type": e.watch_type.value,
            "label": e.label,
            "keyword": e.keyword,
            "qdrant_point_id": e.qdrant_point_id,
            "person_id": e.person_id,
            "is_active": e.is_active,
        }
        for e in entries
    ]


@router.delete("/watchlist/{watchlist_id}")
def remove_watchlist_entry(
    watchlist_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Deactivate a watchlist entry (soft delete)."""
    entry = deactivate_watchlist_entry(db, watchlist_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Watchlist entry not found")
    return {"id": entry.id, "is_active": entry.is_active}


@router.get("/alerts")
def get_alerts(
    status: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Return alerts, optionally filtered by status ('new' or 'dismissed')."""
    alert_status = None
    if status == "new":
        alert_status = AlertStatus.NEW
    elif status == "dismissed":
        alert_status = AlertStatus.DISMISSED
    alerts = list_alerts(db, alert_status)
    return [
        {
            "id": a.id,
            "watchlist_id": a.watchlist_id,
            "uploaded_file_id": a.uploaded_file_id,
            "alert_type": a.alert_type.value,
            "detected_data": a.detected_data,
            "status": a.status.value,
            "detected_at": a.detected_at.isoformat(),
        }
        for a in alerts
    ]


@router.post("/alerts/{alert_id}/dismiss")
def dismiss_alert_endpoint(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Mark an alert as dismissed."""
    alert = dismiss_alert(db, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"id": alert.id, "status": alert.status.value}
