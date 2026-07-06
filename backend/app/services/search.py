from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.entity_extraction import EntityExtraction
from app.models.uploaded_file import UploadedFile

_clip_model = None
_clip_preprocess = None
_clip_tokenizer = None


def _get_clip():
    """Lazy-load and cache CLIP model, preprocess, and tokenizer."""
    global _clip_model, _clip_preprocess, _clip_tokenizer
    if _clip_model is None:
        import open_clip

        model, _, preprocess = open_clip.create_model_and_transforms(
            "ViT-B-32-quickgelu", pretrained="openai"
        )
        model.eval()
        _clip_model = model
        _clip_preprocess = preprocess
        _clip_tokenizer = open_clip.get_tokenizer("ViT-B-32-quickgelu")
    return _clip_model, _clip_preprocess, _clip_tokenizer


def search_text(query: str, top_k: int = 10) -> list[dict]:
    """
    Semantic search across ingested document chunks.

    Args:
        query (str): Natural-language query string.
        top_k (int): Maximum number of results to return.

    Returns:
        list[dict]: Ranked hits, each with file_id, chunk_index, text, score.

    Notes:
        Embeds the query via OpenAI text-embedding-3-large and searches the
        "text" Qdrant collection. Requires EMBEDDINGS_API_KEY to be set.
        Qdrant and the embeddings client are imported lazily so this module
        can be imported without those services being available.
    """
    from app.services.embeddings.text import embed_text_chunks
    from app.vectorstore import client as qdrant_client

    vectors = embed_text_chunks([query])
    hits = qdrant_client.search(
        collection_name="text", query_vector=vectors[0], limit=top_k
    )
    return [
        {
            "file_id": hit.payload["uploaded_file_id"],
            "chunk_index": hit.payload.get("chunk_index", 0),
            "text": hit.payload.get("text", ""),
            "score": round(hit.score, 4),
        }
        for hit in hits
    ]


def search_audio(query: str, top_k: int = 10) -> list[dict]:
    """
    Semantic search across audio transcript segments.

    Args:
        query (str): Natural-language query string.
        top_k (int): Maximum number of results to return.

    Returns:
        list[dict]: Ranked hits, each with file_id, start, end, text, score.

    Notes:
        Embeds the query via OpenAI text-embedding-3-large and searches the
        "audio" Qdrant collection (transcript segment embeddings). Qdrant
        and embeddings client are imported lazily.
    """
    from app.services.embeddings.text import embed_text_chunks
    from app.vectorstore import client as qdrant_client

    vectors = embed_text_chunks([query])
    hits = qdrant_client.search(
        collection_name="audio", query_vector=vectors[0], limit=top_k
    )
    return [
        {
            "file_id": hit.payload["uploaded_file_id"],
            "start": hit.payload.get("start"),
            "end": hit.payload.get("end"),
            "text": hit.payload.get("text", ""),
            "score": round(hit.score, 4),
        }
        for hit in hits
    ]


def search_video_frames(query: str, top_k: int = 10) -> list[dict]:
    """
    Natural-language visual search across ingested video frames.

    Args:
        query (str): Text description of what to look for in frames.
        top_k (int): Maximum number of results to return.

    Returns:
        list[dict]: Ranked hits, each with file_id, timestamp, ocr_text, score.

    Notes:
        Encodes the query as a CLIP text embedding (ViT-B/32, 512-dim) and
        searches the "video_frames" collection. CLIP and Qdrant are imported
        lazily. Cross-modal search: text query → image embeddings.
    """
    import torch

    from app.vectorstore import client as qdrant_client

    model, _, tokenizer = _get_clip()
    tokens = tokenizer([query])
    with torch.no_grad():
        text_features = model.encode_text(tokens)
    query_vector = text_features[0].tolist()

    hits = qdrant_client.search(
        collection_name="video_frames", query_vector=query_vector, limit=top_k
    )
    return [
        {
            "file_id": hit.payload["uploaded_file_id"],
            "timestamp": hit.payload.get("timestamp"),
            "ocr_text": hit.payload.get("ocr_text", ""),
            "score": round(hit.score, 4),
        }
        for hit in hits
    ]


def search_faces(image_bgr, top_k: int = 10) -> list[dict]:
    """
    Visual similarity search for faces across all ingested files.

    Args:
        image_bgr: A BGR numpy array of the query face image.
        top_k (int): Maximum number of results to return.

    Returns:
        list[dict]: Ranked hits, each with file_id, frame_timestamp, score.

    Notes:
        Embeds the query image using CLIP ViT-B/32 (512-dim) and searches the
        "faces" Qdrant collection. identity resolution (linking hits to a
        Person row) happens in Phase 10.
    """
    import cv2
    import torch
    from PIL import Image

    from app.vectorstore import client as qdrant_client

    clip_model, clip_preprocess, _ = _get_clip()
    pil_image = Image.fromarray(cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB))
    tensor = clip_preprocess(pil_image).unsqueeze(0)
    with torch.no_grad():
        embedding = clip_model.encode_image(tensor)
    query_vector = embedding[0].tolist()

    hits = qdrant_client.search(
        collection_name="faces", query_vector=query_vector, limit=top_k
    )
    return [
        {
            "file_id": hit.payload["uploaded_file_id"],
            "frame_timestamp": hit.payload.get("frame_timestamp"),
            "score": round(hit.score, 4),
        }
        for hit in hits
    ]


def search_voiceprints(audio_path: str, top_k: int = 10) -> list[dict]:
    """
    Speaker similarity search across ingested audio and video files.

    Args:
        audio_path (str): Path to the query audio file on disk.
        top_k (int): Maximum number of results to return.

    Returns:
        list[dict]: Ranked hits, each with file_id, score.

    Notes:
        Computes a Resemblyzer 256-dim d-vector for the query audio and
        searches the "voiceprints" Qdrant collection. Resemblyzer and
        Qdrant are imported lazily.
    """
    from app.services.embeddings.audio import embed_voice
    from app.vectorstore import client as qdrant_client

    query_vector = embed_voice(audio_path)
    hits = qdrant_client.search(
        collection_name="voiceprints", query_vector=query_vector, limit=top_k
    )
    return [
        {
            "file_id": hit.payload["uploaded_file_id"],
            "score": round(hit.score, 4),
        }
        for hit in hits
    ]


def search_keyword(db: Session, keyword: str, top_k: int = 50) -> list[dict]:
    """
    Case-insensitive keyword search across file names and extracted entities.

    Args:
        db (Session): An active SQLAlchemy session.
        keyword (str): The keyword to search for.
        top_k (int): Maximum total results to return.

    Returns:
        list[dict]: Matching results with file_id, match_type, and value.
            match_type is "filename" or "entity"; entity results also include
            entity_type.

    Notes:
        Pure Postgres (or SQLite for tests) — no Qdrant dependency. Searches
        UploadedFile.filename and EntityExtraction.value via ILIKE. De-duplicates
        filename matches but not entity matches (multiple entity types can match
        the same file).
    """
    pattern = f"%{keyword}%"

    file_hits = (
        db.query(UploadedFile)
        .filter(UploadedFile.filename.ilike(pattern))
        .limit(top_k)
        .all()
    )

    entity_hits = (
        db.query(EntityExtraction)
        .filter(EntityExtraction.value.ilike(pattern))
        .limit(top_k)
        .all()
    )

    results: list[dict] = []
    seen_file_ids: set[int] = set()

    for f in file_hits:
        if f.id not in seen_file_ids:
            seen_file_ids.add(f.id)
            results.append(
                {"file_id": f.id, "match_type": "filename", "value": f.filename}
            )

    for e in entity_hits:
        results.append(
            {
                "file_id": e.uploaded_file_id,
                "match_type": "entity",
                "entity_type": e.entity_type.value,
                "value": e.value,
            }
        )

    return results[:top_k]
