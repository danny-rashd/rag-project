from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

UPLOAD_SUBDIR = "uploads"
MAX_UPLOAD_SIZE_BYTES = 200 * 1024 * 1024  # 200 MB, covers the demo sample sizes in the proposal mockups

TEXT_EMBEDDING_DIM = 1024  # deepseek-embedding
# "audio" stores semantic embeddings of the transcript (same model/dim as
# text) so unified semantic search covers audio content too. Speaker
# identity vectors live separately in "voiceprints" (see VOICEPRINT_EMBEDDING_DIM).
AUDIO_EMBEDDING_DIM = 1024
VIDEO_EMBEDDING_DIM = 512  # CLIP ViT-B/32 frame embeddings (local CPU substitute for VideoCLIP-XL)
FACE_EMBEDDING_DIM = 512  # CLIP ViT-B/32 embedding of the cropped face region (local substitute for ArcFace)
VOICEPRINT_EMBEDDING_DIM = 256  # Resemblyzer speaker (d-vector) embedding

QDRANT_COLLECTIONS: dict[str, int] = {
    "text": TEXT_EMBEDDING_DIM,
    "audio": AUDIO_EMBEDDING_DIM,
    "video_frames": VIDEO_EMBEDDING_DIM,
    "faces": FACE_EMBEDDING_DIM,
    "voiceprints": VOICEPRINT_EMBEDDING_DIM,
}

JWT_ALGORITHM = "HS256"

TEXT_EMBEDDING_MODEL = "BAAI/bge-large-en-v1.5"
TEXT_CHUNK_SIZE_CHARS = 1500
TEXT_CHUNK_OVERLAP_CHARS = 200

# Language detection samples only the start of a document — language is
# uniform across a file, so reading the whole thing wastes time on large uploads.
LANGUAGE_DETECTION_SAMPLE_CHARS = 4000

ASR_MODEL_SIZE = "base"  # faster-whisper model size; local CPU substitute for parakeet-ctc-0.6b

VIDEO_MAX_SAMPLED_FRAMES = 8  # evenly-sampled frames per video, bounds demo processing cost


class Settings(BaseSettings):
    database_url: str
    qdrant_url: str
    anthropic_api_key: str = ""
    embeddings_api_key: str = ""
    secret_key: str
    jwt_expire_minutes: int = 10080
    data_dir: str = "../data/samples"
    demo_admin_username: str = "admin"
    demo_admin_password: str = "localpass"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
