from __future__ import annotations

import math

from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.enums import AlertStatus, AlertType, WatchType
from app.models.watchlist import Watchlist

FACE_MATCH_THRESHOLD = 0.85
VOICE_MATCH_THRESHOLD = 0.85


def _cosine_sim(a: list[float], b: list[float]) -> float:
    """
    Compute the cosine similarity between two equal-length float vectors.

    Args:
        a (list[float]): First vector.
        b (list[float]): Second vector.

    Returns:
        float: Cosine similarity in [–1, 1]; returns 0.0 for zero vectors.

    Notes:
        Used for manual similarity comparison when Qdrant scroll results are
        retrieved with their raw vectors instead of going through a search call.
    """
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


# --- watchlist CRUD ---


def register_keyword(db: Session, label: str, keyword: str) -> Watchlist:
    """
    Register a new keyword watchlist entry.

    Args:
        db (Session): An active SQLAlchemy session.
        label (str): Human-readable name for this watchlist entry.
        keyword (str): The keyword or phrase to watch for.

    Returns:
        Watchlist: The created, committed Watchlist row.

    Notes:
        Matching is case-insensitive substring search over transcript and
        document text. Activate/deactivate via deactivate_watchlist_entry.
    """
    entry = Watchlist(watch_type=WatchType.KEYWORD, label=label, keyword=keyword, is_active=True)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def register_face(
    db: Session, label: str, qdrant_point_id: str, person_id: int | None = None
) -> Watchlist:
    """
    Register a face as a watchlist entry using its Qdrant point ID.

    Args:
        db (Session): An active SQLAlchemy session.
        label (str): Human-readable name for this entry.
        qdrant_point_id (str): The UUID of the reference face vector in Qdrant.
        person_id (int | None): Optional Person row to link.

    Returns:
        Watchlist: The created, committed Watchlist row.

    Notes:
        The reference vector must already exist in the "faces" collection.
        Matching compares cosine similarity against FACE_MATCH_THRESHOLD.
    """
    entry = Watchlist(
        watch_type=WatchType.FACE,
        label=label,
        qdrant_point_id=qdrant_point_id,
        person_id=person_id,
        is_active=True,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def register_voiceprint(
    db: Session, label: str, qdrant_point_id: str, person_id: int | None = None
) -> Watchlist:
    """
    Register a voice-print as a watchlist entry using its Qdrant point ID.

    Args:
        db (Session): An active SQLAlchemy session.
        label (str): Human-readable name for this entry.
        qdrant_point_id (str): The UUID of the reference voice vector in Qdrant.
        person_id (int | None): Optional Person row to link.

    Returns:
        Watchlist: The created, committed Watchlist row.

    Notes:
        The reference vector must already exist in the "voiceprints" collection.
        Matching compares cosine similarity against VOICE_MATCH_THRESHOLD.
    """
    entry = Watchlist(
        watch_type=WatchType.VOICEPRINT,
        label=label,
        qdrant_point_id=qdrant_point_id,
        person_id=person_id,
        is_active=True,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_watchlist(db: Session) -> list[Watchlist]:
    """
    Return all watchlist entries ordered by creation time (newest first).

    Args:
        db (Session): An active SQLAlchemy session.

    Returns:
        list[Watchlist]: All Watchlist rows including inactive ones.

    Notes:
        Includes deactivated entries so operators can review history.
        Filter on is_active in the caller if only active entries are needed.
    """
    return db.query(Watchlist).order_by(Watchlist.created_at.desc()).all()


def deactivate_watchlist_entry(db: Session, watchlist_id: int) -> Watchlist | None:
    """
    Deactivate a watchlist entry so it no longer triggers alerts.

    Args:
        db (Session): An active SQLAlchemy session.
        watchlist_id (int): The Watchlist row's primary key.

    Returns:
        Watchlist | None: The updated row, or None if not found.

    Notes:
        Soft-delete only — the row remains in the database for audit purposes.
        Existing alerts from this entry are not affected.
    """
    entry = db.get(Watchlist, watchlist_id)
    if entry is None:
        return None
    entry.is_active = False
    db.commit()
    db.refresh(entry)
    return entry


# --- alert checking ---


def check_keyword_alerts(
    db: Session, uploaded_file_id: int, text: str
) -> list[Alert]:
    """
    Check text content against all active keyword watchlist entries.

    Args:
        db (Session): An active SQLAlchemy session.
        uploaded_file_id (int): The UploadedFile row this text belongs to.
        text (str): The text to scan (transcript or document content).

    Returns:
        list[Alert]: Newly created Alert rows for every keyword match found.
            Empty if no active keyword entries or no matches.

    Notes:
        Case-insensitive substring search. A separate Alert is created for
        each matching watchlist entry. Duplicate alerts (same file + watchlist
        entry) are not de-duplicated — the caller should avoid re-running on
        the same file.
    """
    active_entries = (
        db.query(Watchlist)
        .filter(
            Watchlist.is_active.is_(True),
            Watchlist.watch_type == WatchType.KEYWORD,
        )
        .all()
    )
    if not active_entries or not text.strip():
        return []

    text_lower = text.lower()
    alerts: list[Alert] = []
    for entry in active_entries:
        if entry.keyword and entry.keyword.lower() in text_lower:
            alert = Alert(
                watchlist_id=entry.id,
                uploaded_file_id=uploaded_file_id,
                alert_type=AlertType.KEYWORD,
                detected_data=f"Keyword '{entry.keyword}' matched ({entry.label})"[:255],
                status=AlertStatus.NEW,
            )
            alerts.append(alert)

    if alerts:
        db.add_all(alerts)
        db.commit()
        for a in alerts:
            db.refresh(a)
    return alerts


def check_vector_alerts(
    db: Session,
    uploaded_file_id: int,
    collection_name: str,
    watch_type: WatchType,
    alert_type: AlertType,
    threshold: float,
) -> list[Alert]:
    """
    Compare vectors in an uploaded file against watchlist entries for that type.

    Args:
        db (Session): An active SQLAlchemy session.
        uploaded_file_id (int): The UploadedFile row's primary key.
        collection_name (str): Qdrant collection to search ("faces" or "voiceprints").
        watch_type (WatchType): FACE or VOICEPRINT.
        alert_type (AlertType): FACE_MATCH or VOICE_PRINT.
        threshold (float): Cosine similarity score required to trigger an alert.

    Returns:
        list[Alert]: Newly created Alert rows for each watchlist entry that
            matched at least one vector from the uploaded file.

    Notes:
        Retrieves each watchlist reference vector by qdrant_point_id, then
        computes cosine similarity against all vectors from the uploaded file
        in the same collection. At most one alert is created per watchlist
        entry per file (the first vector exceeding the threshold wins).
        Qdrant must be reachable — callers should skip this in environments
        where Qdrant is unavailable.
    """
    from qdrant_client.http.models import FieldCondition, Filter, MatchValue

    from app.vectorstore import client as qdrant_client

    active_entries = (
        db.query(Watchlist)
        .filter(
            Watchlist.is_active.is_(True),
            Watchlist.watch_type == watch_type,
            Watchlist.qdrant_point_id.is_not(None),
        )
        .all()
    )
    if not active_entries:
        return []

    file_points, _ = qdrant_client.scroll(
        collection_name=collection_name,
        scroll_filter=Filter(
            must=[
                FieldCondition(
                    key="uploaded_file_id",
                    match=MatchValue(value=uploaded_file_id),
                )
            ]
        ),
        limit=200,
        with_vectors=True,
    )
    if not file_points:
        return []

    alerts: list[Alert] = []
    for entry in active_entries:
        ref = qdrant_client.retrieve(
            collection_name=collection_name,
            ids=[entry.qdrant_point_id],
            with_vectors=True,
        )
        if not ref or ref[0].vector is None:
            continue
        ref_vector = ref[0].vector
        best_score = max(
            _cosine_sim(ref_vector, fp.vector) for fp in file_points if fp.vector
        )
        if best_score >= threshold:
            alert = Alert(
                watchlist_id=entry.id,
                uploaded_file_id=uploaded_file_id,
                alert_type=alert_type,
                detected_data=f"Score: {best_score:.3f} ({entry.label})"[:255],
                status=AlertStatus.NEW,
            )
            alerts.append(alert)

    if alerts:
        db.add_all(alerts)
        db.commit()
        for a in alerts:
            db.refresh(a)
    return alerts


def check_all_alerts(
    db: Session, uploaded_file_id: int, text: str = "", run_vector_checks: bool = False
) -> list[Alert]:
    """
    Run all watchlist checks for a newly ingested file.

    Args:
        db (Session): An active SQLAlchemy session.
        uploaded_file_id (int): The UploadedFile row's primary key.
        text (str): Text content (transcript or document text) for keyword checks.
        run_vector_checks (bool): If True, also run face and voice-print checks
            (requires Qdrant to be reachable).

    Returns:
        list[Alert]: All alerts created across keyword and (optionally) vector checks.

    Notes:
        Keyword checks always run if text is provided. Vector checks are gated
        by run_vector_checks to allow callers to skip them when Qdrant is
        unavailable (e.g. during testing).
    """
    alerts = check_keyword_alerts(db, uploaded_file_id, text)
    if run_vector_checks:
        alerts += check_vector_alerts(
            db, uploaded_file_id, "faces", WatchType.FACE, AlertType.FACE_MATCH, FACE_MATCH_THRESHOLD
        )
        alerts += check_vector_alerts(
            db, uploaded_file_id, "voiceprints", WatchType.VOICEPRINT, AlertType.VOICE_PRINT, VOICE_MATCH_THRESHOLD
        )
    return alerts


# --- alert management ---


def list_alerts(db: Session, status: AlertStatus | None = None) -> list[Alert]:
    """
    Return alerts, optionally filtered by status.

    Args:
        db (Session): An active SQLAlchemy session.
        status (AlertStatus | None): If provided, only return alerts in this status.

    Returns:
        list[Alert]: Matching Alert rows, newest first.

    Notes:
        Pass status=AlertStatus.NEW to show only unread alerts.
    """
    query = db.query(Alert).order_by(Alert.detected_at.desc())
    if status is not None:
        query = query.filter(Alert.status == status)
    return query.all()


def dismiss_alert(db: Session, alert_id: int) -> Alert | None:
    """
    Mark an alert as dismissed.

    Args:
        db (Session): An active SQLAlchemy session.
        alert_id (int): The Alert row's primary key.

    Returns:
        Alert | None: The updated Alert row, or None if not found.

    Notes:
        Dismissed alerts remain in the database for audit purposes.
        They are excluded from the default "new alerts" feed via list_alerts.
    """
    alert = db.get(Alert, alert_id)
    if alert is None:
        return None
    alert.status = AlertStatus.DISMISSED
    db.commit()
    db.refresh(alert)
    return alert
