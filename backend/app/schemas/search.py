from typing import Any

from pydantic import BaseModel


class TextSearchRequest(BaseModel):
    query: str
    top_k: int = 10
