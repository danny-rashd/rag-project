import uuid

import cv2
import numpy as np
import open_clip
import pytesseract
import torch
from PIL import Image
from sqlalchemy.orm import Session

from app.config import VIDEO_MAX_SAMPLED_FRAMES
from app.models.face_ref import FaceRef
from app.vectorstore import client as qdrant_client

_clip_model: torch.nn.Module | None = None
_clip_preprocess = None
_face_cascade: cv2.CascadeClassifier | None = None


def _get_clip():
    global _clip_model, _clip_preprocess
    if _clip_model is None:
        model, _, preprocess = open_clip.create_model_and_transforms(
            "ViT-B-32-quickgelu", pretrained="openai"
        )
        model.eval()
        _clip_model = model
        _clip_preprocess = preprocess
    return _clip_model, _clip_preprocess


def _get_face_cascade() -> cv2.CascadeClassifier:
    global _face_cascade
    if _face_cascade is None:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        _face_cascade = cv2.CascadeClassifier(cascade_path)
    return _face_cascade


def extract_frames(
    storage_path: str, max_frames: int = VIDEO_MAX_SAMPLED_FRAMES
) -> list[tuple[float, np.ndarray]]:
    """
    Sample evenly-spaced frames from a video file.

    Args:
        storage_path (str): Path to the stored video file on disk.
        max_frames (int): Maximum number of frames to sample.

    Returns:
        list[tuple[float, np.ndarray]]: (timestamp_seconds, BGR frame)
            pairs in chronological order. Empty list for an unreadable or
            zero-frame video.

    Notes:
        Sampling is evenly spaced across the full video, not a fixed
        frame rate, so cost stays bounded regardless of video length.
    """
    capture = cv2.VideoCapture(storage_path)
    try:
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = capture.get(cv2.CAP_PROP_FPS) or 1.0
        if total_frames <= 0:
            return []
        sample_count = min(max_frames, total_frames)
        frame_indices = [
            round(i * (total_frames - 1) / max(sample_count - 1, 1)) for i in range(sample_count)
        ]
        frames = []
        for index in frame_indices:
            capture.set(cv2.CAP_PROP_POS_FRAMES, index)
            success, frame = capture.read()
            if success:
                frames.append((index / fps, frame))
        return frames
    finally:
        capture.release()


def run_ocr(frame: np.ndarray) -> str:
    """
    Extract any visible text from a video frame.

    Args:
        frame (np.ndarray): A BGR frame as returned by extract_frames.

    Returns:
        str: The recognized text, possibly empty.

    Notes:
        Uses the local tesseract binary via pytesseract.
    """
    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    return pytesseract.image_to_string(image).strip()


def embed_image(image: np.ndarray) -> list[float]:
    """
    Embed an image (a full frame or a cropped region) for similarity search.

    Args:
        image (np.ndarray): A BGR image array.

    Returns:
        list[float]: A 512-dimensional CLIP embedding.

    Notes:
        Uses CLIP ViT-B/32 — the local CPU substitute for VideoCLIP-XL
        (frames) and a dedicated face-recognition model (face crops)
        documented in SPECS.md.
    """
    model, preprocess = _get_clip()
    pil_image = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    tensor = preprocess(pil_image).unsqueeze(0)
    with torch.no_grad():
        embedding = model.encode_image(tensor)
    return embedding[0].tolist()


def detect_faces(frame: np.ndarray) -> list[tuple[int, int, int, int]]:
    """
    Detect face bounding boxes in a video frame.

    Args:
        frame (np.ndarray): A BGR frame as returned by extract_frames.

    Returns:
        list[tuple[int, int, int, int]]: (x, y, width, height) boxes for
            each detected face, possibly empty.

    Notes:
        Uses OpenCV's bundled Haar cascade — the local substitute for a
        dedicated face-detection model documented in SPECS.md.
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    boxes = _get_face_cascade().detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
    )
    return [tuple(int(value) for value in box) for box in boxes]


def embed_and_store_video(db: Session, uploaded_file_id: int, storage_path: str) -> list[FaceRef]:
    """
    Extract, embed, and store a video's frames and any detected faces.

    Args:
        db (Session): An active SQLAlchemy session.
        uploaded_file_id (int): The UploadedFile row this video belongs to.
        storage_path (str): Path to the stored video file on disk.

    Returns:
        list[FaceRef]: The created face-reference rows, one per detected
            face across all sampled frames (possibly empty).

    Notes:
        Stores frame embeddings + OCR text in "video_frames" and face-crop
        embeddings in "faces". person_id on each FaceRef is left unset —
        identity resolution happens in later phases.
    """
    frames = extract_frames(storage_path)
    frame_points = []
    face_refs: list[FaceRef] = []

    for timestamp, frame in frames:
        frame_points.append(
            {
                "id": str(uuid.uuid4()),
                "vector": embed_image(frame),
                "payload": {
                    "uploaded_file_id": uploaded_file_id,
                    "timestamp": timestamp,
                    "ocr_text": run_ocr(frame),
                },
            }
        )

        for x, y, w, h in detect_faces(frame):
            crop = frame[y : y + h, x : x + w]
            if crop.size == 0:
                continue
            face_point_id = str(uuid.uuid4())
            qdrant_client.upsert(
                collection_name="faces",
                points=[
                    {
                        "id": face_point_id,
                        "vector": embed_image(crop),
                        "payload": {
                            "uploaded_file_id": uploaded_file_id,
                            "frame_timestamp": timestamp,
                        },
                    }
                ],
            )
            face_refs.append(
                FaceRef(
                    uploaded_file_id=uploaded_file_id,
                    qdrant_point_id=face_point_id,
                    frame_timestamp=timestamp,
                )
            )

    if frame_points:
        qdrant_client.upsert(collection_name="video_frames", points=frame_points)

    if face_refs:
        db.add_all(face_refs)
        db.commit()
        for ref in face_refs:
            db.refresh(ref)

    return face_refs
