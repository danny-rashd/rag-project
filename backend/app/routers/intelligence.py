from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entity_extraction import EntityExtraction
from app.models.enums import FileStatus
from app.models.uploaded_file import UploadedFile
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.person import PersonCreate
from app.services.intelligence.accompany import (
    find_co_occurrences_in_file,
    get_top_co_appearances,
    list_accompany_relations,
)
from app.services.intelligence.entity_extraction import extract_entities_from_text
from app.services.intelligence.profiling import (
    create_person,
    get_person_profile,
    link_face_to_person,
    link_voiceprint_to_person,
    list_persons,
)
from app.services.intelligence.reporting import (
    generate_report,
    get_report,
    list_reports,
)
from app.services.intelligence.summarization import summarize_file

router = APIRouter(prefix="/api/intelligence", tags=["intelligence"])


# --- persons ---


@router.post("/persons", status_code=201)
def create_person_endpoint(
    body: PersonCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Create a new target person profile."""
    person = create_person(db, **body.model_dump(exclude_none=True))
    return get_person_profile(db, person.id)


@router.get("/persons")
def list_persons_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Return a summary list of all persons."""
    return list_persons(db)


@router.get("/persons/{person_id}")
def get_person_endpoint(
    person_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Return the full profile for a person."""
    profile = get_person_profile(db, person_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Person not found")
    return profile


@router.post("/persons/{person_id}/link-face/{face_ref_id}")
def link_face_endpoint(
    person_id: int,
    face_ref_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Link a FaceRef to a Person for identity resolution."""
    ref = link_face_to_person(db, face_ref_id, person_id)
    if ref is None:
        raise HTTPException(status_code=404, detail="FaceRef not found")
    return {"face_ref_id": ref.id, "person_id": ref.person_id}


@router.post("/persons/{person_id}/link-voiceprint/{vp_id}")
def link_voiceprint_endpoint(
    person_id: int,
    vp_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Link a VoicePrintRef to a Person."""
    ref = link_voiceprint_to_person(db, vp_id, person_id)
    if ref is None:
        raise HTTPException(status_code=404, detail="VoicePrintRef not found")
    return {"voiceprint_id": ref.id, "person_id": ref.person_id}


# --- summarization ---


@router.post("/files/{file_id}/summarize")
def summarize_endpoint(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Summarise an uploaded file using Claude."""
    uploaded = db.get(UploadedFile, file_id)
    if uploaded is None:
        raise HTTPException(status_code=404, detail="File not found")
    summary = summarize_file(db, file_id)
    return {"file_id": file_id, "summary": summary}


# --- entity extraction ---


@router.post("/files/{file_id}/extract-entities")
def extract_entities_endpoint(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Extract named entities from an uploaded file using Claude."""
    uploaded = db.get(UploadedFile, file_id)
    if uploaded is None:
        raise HTTPException(status_code=404, detail="File not found")
    from app.services.intelligence.entity_extraction import extract_entities_for_file  # noqa: PLC0415

    entities = extract_entities_for_file(
        db, file_id, uploaded.storage_path, uploaded.modality
    )
    return {
        "file_id": file_id,
        "entity_count": len(entities),
        "entities": [
            {
                "id": e.id,
                "entity_type": e.entity_type.value,
                "value": e.value,
                "confidence": e.confidence,
            }
            for e in entities
        ],
    }


@router.get("/files/{file_id}/entities")
def list_entities_endpoint(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Return previously extracted entities for a file."""
    entities = (
        db.query(EntityExtraction)
        .filter(EntityExtraction.uploaded_file_id == file_id)
        .all()
    )
    return [
        {
            "id": e.id,
            "entity_type": e.entity_type.value,
            "value": e.value,
            "confidence": e.confidence,
        }
        for e in entities
    ]


# --- accompany analysis ---


@router.get("/accompany")
def list_accompany_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Return all co-appearance relations, ordered by count descending."""
    return list_accompany_relations(db)


@router.get("/persons/{person_id}/co-appearances")
def person_co_appearances_endpoint(
    person_id: int,
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Return the top co-appearing persons for a given person."""
    return get_top_co_appearances(db, person_id, limit)


@router.post("/files/{file_id}/find-co-occurrences")
def find_co_occurrences_endpoint(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Record co-appearance edges for all identified persons in a file."""
    uploaded = db.get(UploadedFile, file_id)
    if uploaded is None:
        raise HTTPException(status_code=404, detail="File not found")
    relations = find_co_occurrences_in_file(db, file_id)
    return {
        "file_id": file_id,
        "new_relations": len(relations),
    }


# --- reporting ---


@router.post("/reports", status_code=201)
def generate_report_endpoint(
    body: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Generate a report from a template and input data."""
    template_name = body.get("template_name")
    inputs = body.get("inputs", {})
    if not template_name:
        raise HTTPException(status_code=400, detail="template_name is required")
    try:
        report = generate_report(db, template_name, inputs, current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "id": report.id,
        "template_name": report.template_name,
        "output_path": report.output_path,
        "generated_at": report.generated_at.isoformat(),
    }


@router.get("/reports")
def list_reports_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Return all reports generated by the current user."""
    reports = list_reports(db, current_user.id)
    return [
        {
            "id": r.id,
            "template_name": r.template_name,
            "output_path": r.output_path,
            "generated_at": r.generated_at.isoformat(),
        }
        for r in reports
    ]
