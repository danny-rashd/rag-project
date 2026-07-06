from __future__ import annotations

from anthropic import Anthropic
from sqlalchemy.orm import Session

from app.config import settings
from app.services.search import search_audio, search_keyword, search_text

AGENT_MODEL = "claude-sonnet-5"
MAX_AGENT_ITERATIONS = 5

_SYSTEM_PROMPT = """You are DataIntell, an AI intelligence analyst.
You help operators search, summarize, and extract insights from ingested files
(documents, audio, and video). Always cite the file_id of every source you use.

Available tools let you search for content. After calling a tool, synthesise
the results into a clear, concise answer. If a query cannot be answered from
the available data, say so explicitly."""

_TOOLS: list[dict] = [
    {
        "name": "search_documents",
        "description": (
            "Semantic search across ingested document text chunks. "
            "Use for questions about document content."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural-language search query"},
                "top_k": {"type": "integer", "description": "Max results to return", "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "search_audio_transcripts",
        "description": (
            "Search audio and video transcript segments by content. "
            "Use for questions about what was said in audio or video files."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural-language search query"},
                "top_k": {"type": "integer", "description": "Max results to return", "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "search_by_keyword",
        "description": (
            "Case-insensitive keyword search across file names and extracted entities. "
            "Use for looking up specific names, terms, or file identifiers."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "description": "Keyword or phrase to search for"},
                "top_k": {"type": "integer", "description": "Max results to return", "default": 20},
            },
            "required": ["keyword"],
        },
    },
]

_anthropic_client: Anthropic | None = None


def _get_client() -> Anthropic:
    global _anthropic_client
    if _anthropic_client is None:
        _anthropic_client = Anthropic(api_key=settings.anthropic_api_key)
    return _anthropic_client


def _format_results(results: list[dict]) -> str:
    """
    Format a list of search result dicts as a readable string for the agent.

    Args:
        results (list[dict]): Raw results from a search function.

    Returns:
        str: Human-readable summary, or a "no results" message.

    Notes:
        Each dict must have at least a "file_id" key. Extra keys (text, score,
        entity_type, etc.) are included when present.
    """
    if not results:
        return "No results found."
    lines = []
    for hit in results:
        file_id = hit.get("file_id", "?")
        parts = [f"[file_id={file_id}]"]
        for key in ("text", "value", "entity_type", "score", "timestamp", "start", "end"):
            if key in hit and hit[key] is not None:
                parts.append(f"{key}={hit[key]!r}")
        lines.append(" ".join(parts))
    return "\n".join(lines)


def _execute_tool(tool_name: str, tool_input: dict, db: Session) -> str:
    """
    Dispatch a tool call to the appropriate service function.

    Args:
        tool_name (str): Name of the tool as defined in _TOOLS.
        tool_input (dict): Arguments provided by the model for the tool.
        db (Session): An active SQLAlchemy session (needed for keyword search).

    Returns:
        str: Tool result formatted as a plain-text string.

    Notes:
        Unknown tool names return an error string rather than raising so that
        the agent loop can continue and the model can self-correct.
    """
    if tool_name == "search_documents":
        results = search_text(tool_input["query"], tool_input.get("top_k", 5))
        return _format_results(results)
    if tool_name == "search_audio_transcripts":
        results = search_audio(tool_input["query"], tool_input.get("top_k", 5))
        return _format_results(results)
    if tool_name == "search_by_keyword":
        results = search_keyword(db, tool_input["keyword"], tool_input.get("top_k", 20))
        return _format_results(results)
    return f"Error: unknown tool '{tool_name}'"


def run_agent(db: Session, user_message: str) -> dict[str, str | list[str]]:
    """
    Run the intelligence agent on a natural-language user query.

    Args:
        db (Session): An active SQLAlchemy session (passed to tools that need it).
        user_message (str): The user's question or instruction.

    Returns:
        dict[str, str | list[str]]: {"answer": final_text, "tool_calls": [tool_name, ...]}.
            "answer" is the model's final synthesised response.
            "tool_calls" lists each tool invoked during the session, in order.

    Notes:
        Runs a standard Anthropic agentic loop: call Claude → execute tool
        calls → feed results back → repeat until stop_reason is "end_turn" or
        MAX_AGENT_ITERATIONS is reached. Requires ANTHROPIC_API_KEY to be set.
    """
    client = _get_client()
    messages: list[dict] = [{"role": "user", "content": user_message}]
    tool_calls_made: list[str] = []

    for _ in range(MAX_AGENT_ITERATIONS):
        response = client.messages.create(
            model=AGENT_MODEL,
            max_tokens=2048,
            system=_SYSTEM_PROMPT,
            tools=_TOOLS,
            messages=messages,
        )

        if response.stop_reason == "end_turn":
            answer = next(
                (block.text for block in response.content if hasattr(block, "text")), ""
            )
            return {"answer": answer, "tool_calls": tool_calls_made}

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_calls_made.append(block.name)
                    result_text = _execute_tool(block.name, block.input, db)
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result_text,
                        }
                    )
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})
            continue

        break

    return {"answer": "", "tool_calls": tool_calls_made}
