from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.face_ref import FaceRef
from app.models.person import Person
from app.models.voice_print_ref import VoicePrintRef


def create_person(db: Session, full_name: str, **kwargs) -> Person:
    """
    Create a new Person record with the given fields.

    Args:
        db (Session): An active SQLAlchemy session.
        full_name (str): The person's full name (required).
        **kwargs: Optional Person fields matching column names (e.g., affiliation,
            nationality, phone_number, email_address, etc.).

    Returns:
        Person: The newly created, committed Person row.

    Notes:
        Caller is responsible for supplying only valid Person column names in
        kwargs — unknown keys will raise an AttributeError.
    """
    person = Person(full_name=full_name, **kwargs)
    db.add(person)
    db.commit()
    db.refresh(person)
    return person


def get_person_profile(db: Session, person_id: int) -> dict | None:
    """
    Assemble a full profile dict for a Person, including linked refs.

    Args:
        db (Session): An active SQLAlchemy session.
        person_id (int): The Person row's primary key.

    Returns:
        dict | None: A dict with all scalar Person fields plus "face_count"
            and "voiceprint_count", or None if the person does not exist.

    Notes:
        Counts are used by the frontend profile card; the actual ref rows
        are accessible via the Person ORM relationships if deeper detail is needed.
    """
    person = db.get(Person, person_id)
    if person is None:
        return None
    return {
        "id": person.id,
        "full_name": person.full_name,
        "affiliation": person.affiliation,
        "nationality": person.nationality,
        "date_of_birth": person.date_of_birth.isoformat() if person.date_of_birth else None,
        "place_of_birth": person.place_of_birth,
        "age": person.age,
        "gender": person.gender,
        "race": person.race,
        "home_address": person.home_address,
        "phone_number": person.phone_number,
        "email_address": person.email_address,
        "passport_number": person.passport_number,
        "drivers_license_number": person.drivers_license_number,
        "national_id_number": person.national_id_number,
        "last_seen_file_id": person.last_seen_file_id,
        "face_count": len(person.face_refs),
        "voiceprint_count": len(person.voice_print_refs),
        "created_at": person.created_at.isoformat(),
    }


def list_persons(db: Session) -> list[dict]:
    """
    Return a summary list of all Person records.

    Args:
        db (Session): An active SQLAlchemy session.

    Returns:
        list[dict]: Each dict has id, full_name, affiliation, face_count,
            voiceprint_count — suitable for the persons list page.

    Notes:
        Loads all persons and their ref counts. For large sets a paginated
        query should be used, but demo scale does not require it.
    """
    persons = db.query(Person).all()
    return [
        {
            "id": p.id,
            "full_name": p.full_name,
            "affiliation": p.affiliation,
            "face_count": len(p.face_refs),
            "voiceprint_count": len(p.voice_print_refs),
        }
        for p in persons
    ]


def link_face_to_person(db: Session, face_ref_id: int, person_id: int) -> FaceRef | None:
    """
    Associate a FaceRef row with a Person, enabling identity resolution.

    Args:
        db (Session): An active SQLAlchemy session.
        face_ref_id (int): The FaceRef row's primary key.
        person_id (int): The Person row's primary key.

    Returns:
        FaceRef | None: The updated FaceRef, or None if not found.

    Notes:
        Overwrites any existing person_id on the FaceRef. This is intentional —
        re-identification corrects a previous assignment.
    """
    face_ref = db.get(FaceRef, face_ref_id)
    if face_ref is None:
        return None
    face_ref.person_id = person_id
    db.commit()
    db.refresh(face_ref)
    return face_ref


def link_voiceprint_to_person(
    db: Session, voiceprint_id: int, person_id: int
) -> VoicePrintRef | None:
    """
    Associate a VoicePrintRef row with a Person.

    Args:
        db (Session): An active SQLAlchemy session.
        voiceprint_id (int): The VoicePrintRef row's primary key.
        person_id (int): The Person row's primary key.

    Returns:
        VoicePrintRef | None: The updated VoicePrintRef, or None if not found.

    Notes:
        Overwrites any existing person_id. Same semantics as link_face_to_person.
    """
    vp = db.get(VoicePrintRef, voiceprint_id)
    if vp is None:
        return None
    vp.person_id = person_id
    db.commit()
    db.refresh(vp)
    return vp
