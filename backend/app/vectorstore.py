from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams

from app.config import QDRANT_COLLECTIONS, settings

client = QdrantClient(url=settings.qdrant_url)


def bootstrap_collections() -> None:
    existing = {collection.name for collection in client.get_collections().collections}
    for name, dim in QDRANT_COLLECTIONS.items():
        if name in existing:
            continue
        client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )


# Importing this module ensures every modality's collection exists, so any
# service can rely on the collections being present without re-checking.
bootstrap_collections()
