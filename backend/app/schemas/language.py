from pydantic import BaseModel


class LanguageResult(BaseModel):
    file_id: int
    language: str
    confidence: float
