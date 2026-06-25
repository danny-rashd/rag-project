from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

UPLOAD_SUBDIR = "uploads"
MAX_UPLOAD_SIZE_BYTES = 200 * 1024 * 1024  # 200 MB, covers the demo sample sizes in the proposal mockups

TEXT_EMBEDDING_DIM = 3072  # text-embedding-3-large
AUDIO_EMBEDDING_DIM = 256  # placeholder speaker-embedding dim, refined in Phase 6
VIDEO_EMBEDDING_DIM = 768  # VideoCLIP-XL frame embeddings
FACE_EMBEDDING_DIM = 512  # ArcFace-style face embeddings
VOICEPRINT_EMBEDDING_DIM = 256  # dedicated speaker-embedding model, see SPECS.md Tech Stack

QDRANT_COLLECTIONS: dict[str, int] = {
    "text": TEXT_EMBEDDING_DIM,
    "audio": AUDIO_EMBEDDING_DIM,
    "video_frames": VIDEO_EMBEDDING_DIM,
    "faces": FACE_EMBEDDING_DIM,
    "voiceprints": VOICEPRINT_EMBEDDING_DIM,
}

JWT_ALGORITHM = "HS256"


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
