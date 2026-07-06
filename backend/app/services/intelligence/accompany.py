from __future__ import annotations

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.accompany_relation import AccompanyRelation
from app.models.face_ref import FaceRef


def record_co_appearance(
    db: Session, person_a_id: int, person_b_id: int, uploaded_file_id: int
) -> AccompanyRelation:
    """
    Create or increment the co-appearance edge between two persons.

    Args:
        db (Session): An active SQLAlchemy session.
        person_a_id (int): One person's primary key.
        person_b_id (int): The other person's primary key.
        uploaded_file_id (int): The file in which they co-appear.

    Returns:
        AccompanyRelation: The created or updated relation row.

    Notes:
        The edge is stored with person_a_id < person_b_id to avoid duplicate
        rows — the caller does not need to normalise the order.
        Incrementing is idempotent per file in the sense that calling this
        multiple times for the same pair and file still counts each call.
    """
    a_id, b_id = sorted([person_a_id, person_b_id])
    relation = (
        db.query(AccompanyRelation)
        .filter(
            AccompanyRelation.person_a_id == a_id,
            AccompanyRelation.person_b_id == b_id,
        )
        .first()
    )
    if relation is None:
        relation = AccompanyRelation(
            person_a_id=a_id,
            person_b_id=b_id,
            co_appearance_count=1,
            last_uploaded_file_id=uploaded_file_id,
        )
        db.add(relation)
    else:
        relation.co_appearance_count += 1
        relation.last_uploaded_file_id = uploaded_file_id

    db.commit()
    db.refresh(relation)
    return relation


def find_co_occurrences_in_file(
    db: Session, uploaded_file_id: int
) -> list[AccompanyRelation]:
    """
    Record co-appearance edges for all identified persons in a given file.

    Args:
        db (Session): An active SQLAlchemy session.
        uploaded_file_id (int): The UploadedFile row's primary key.

    Returns:
        list[AccompanyRelation]: All created/updated co-appearance rows.
            Empty if fewer than two persons are identified in the file.

    Notes:
        Only FaceRef rows with a non-null person_id are considered — i.e.,
        faces that have been linked to a known Person via link_face_to_person.
        Each unique person pair generates (or increments) exactly one edge.
    """
    face_refs = (
        db.query(FaceRef)
        .filter(
            FaceRef.uploaded_file_id == uploaded_file_id,
            FaceRef.person_id.is_not(None),
        )
        .all()
    )
    person_ids = sorted({fr.person_id for fr in face_refs})
    relations: list[AccompanyRelation] = []
    for i in range(len(person_ids)):
        for j in range(i + 1, len(person_ids)):
            relation = record_co_appearance(
                db, person_ids[i], person_ids[j], uploaded_file_id
            )
            relations.append(relation)
    return relations


def get_top_co_appearances(
    db: Session, person_id: int, limit: int = 10
) -> list[dict]:
    """
    Return the most frequent co-appearing persons for a given person.

    Args:
        db (Session): An active SQLAlchemy session.
        person_id (int): The subject Person's primary key.
        limit (int): Maximum results to return.

    Returns:
        list[dict]: Each dict has other_person_id, co_appearance_count,
            last_uploaded_file_id, sorted descending by co_appearance_count.

    Notes:
        Edges are stored undirected (a_id < b_id), so both sides of the
        filter must be checked.
    """
    relations = (
        db.query(AccompanyRelation)
        .filter(
            or_(
                AccompanyRelation.person_a_id == person_id,
                AccompanyRelation.person_b_id == person_id,
            )
        )
        .order_by(AccompanyRelation.co_appearance_count.desc())
        .limit(limit)
        .all()
    )
    results = []
    for r in relations:
        other_id = r.person_b_id if r.person_a_id == person_id else r.person_a_id
        results.append(
            {
                "other_person_id": other_id,
                "co_appearance_count": r.co_appearance_count,
                "last_uploaded_file_id": r.last_uploaded_file_id,
            }
        )
    return results


def list_accompany_relations(db: Session) -> list[dict]:
    """
    Return all co-appearance relations, ordered by count descending.

    Args:
        db (Session): An active SQLAlchemy session.

    Returns:
        list[dict]: All AccompanyRelation rows as dicts with person_a_id,
            person_b_id, co_appearance_count, last_uploaded_file_id.

    Notes:
        For demo scale; large deployments should paginate this query.
    """
    relations = (
        db.query(AccompanyRelation)
        .order_by(AccompanyRelation.co_appearance_count.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "person_a_id": r.person_a_id,
            "person_b_id": r.person_b_id,
            "co_appearance_count": r.co_appearance_count,
            "last_uploaded_file_id": r.last_uploaded_file_id,
        }
        for r in relations
    ]
