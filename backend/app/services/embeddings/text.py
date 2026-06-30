import uuid
from pathlib import Path

from docx import Document
from openai import OpenAI
from pypdf import PdfReader

from app.config import TEXT_CHUNK_OVERLAP_CHARS, TEXT_CHUNK_SIZE_CHARS, TEXT_EMBEDDING_MODEL, settings
from app.vectorstore import client as qdrant_client

_openai_client: OpenAI | None = None


def _get_openai_client() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=settings.embeddings_api_key)
    return _openai_client


def extract_document_text(storage_path: str) -> str:
    """
    Extract plain text from a stored document file.

    Args:
        storage_path (str): Path to the stored file on disk.

    Returns:
        str: The extracted plain text, possibly empty.

    Notes:
        Supports .txt, .pdf, and .docx by extension. Raises ValueError for
        any other extension.
    """
    path = Path(storage_path)
    extension = path.suffix.lower()
    if extension == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore")
    if extension == ".pdf":
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if extension == ".docx":
        document = Document(str(path))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
    raise ValueError(f"Unsupported document extension for text extraction: '{extension}'")


def chunk_text(
    text: str,
    chunk_size: int = TEXT_CHUNK_SIZE_CHARS,
    overlap: int = TEXT_CHUNK_OVERLAP_CHARS,
) -> list[str]:
    """
    Split text into overlapping fixed-size character chunks.

    Args:
        text (str): The text to split.
        chunk_size (int): Maximum characters per chunk.
        overlap (int): Characters of overlap between consecutive chunks.

    Returns:
        list[str]: Non-empty chunks in original order. Empty input
            returns an empty list.

    Notes:
        Character-based chunking, not token-based — simple and
        dependency-free, adequate for demo-scale documents.
    """
    stripped = text.strip()
    if not stripped:
        return []
    chunks = []
    start = 0
    step = chunk_size - overlap
    while start < len(stripped):
        chunk = stripped[start : start + chunk_size].strip()
        if chunk:
            chunks.append(chunk)
        start += step
    return chunks


def embed_text_chunks(chunks: list[str]) -> list[list[float]]:
    """
    Embed a batch of text chunks using the configured embeddings model.

    Args:
        chunks (list[str]): Text chunks to embed.

    Returns:
        list[list[float]]: One embedding vector per input chunk, in order.

    Notes:
        Calls the OpenAI embeddings API; requires settings.embeddings_api_key.
    """
    if not chunks:
        return []
    response = _get_openai_client().embeddings.create(model=TEXT_EMBEDDING_MODEL, input=chunks)
    return [item.embedding for item in response.data]


def embed_and_store_document(uploaded_file_id: int, storage_path: str) -> int:
    """
    Extract, chunk, embed, and store a document's text in Qdrant.

    Args:
        uploaded_file_id (int): The UploadedFile row this content belongs to.
        storage_path (str): Path to the stored document file on disk.

    Returns:
        int: The number of chunks stored.

    Notes:
        Stores into the "text" Qdrant collection with payload
        {uploaded_file_id, chunk_index, text}. Returns 0 without calling
        the embeddings API if the document has no extractable text.
    """
    text = extract_document_text(storage_path)
    chunks = chunk_text(text)
    if not chunks:
        return 0

    vectors = embed_text_chunks(chunks)
    points = [
        {
            "id": str(uuid.uuid4()),
            "vector": vector,
            "payload": {
                "uploaded_file_id": uploaded_file_id,
                "chunk_index": index,
                "text": chunk,
            },
        }
        for index, (chunk, vector) in enumerate(zip(chunks, vectors))
    ]
    qdrant_client.upsert(collection_name="text", points=points)
    return len(points)
