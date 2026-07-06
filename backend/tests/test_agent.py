import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.enums import FileStatus, Modality
from app.models.uploaded_file import UploadedFile
from app.services.agent import _execute_tool, _format_results, run_agent

TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture()
def db_session():
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


# --- helpers that stub Claude API responses ---


class _MockBlock:
    def __init__(self, type: str, **kwargs):
        self.type = type
        for k, v in kwargs.items():
            setattr(self, k, v)


class _MockMessage:
    def __init__(self, content, stop_reason: str):
        self.content = content
        self.stop_reason = stop_reason


def _make_tool_use_message(tool_name: str, tool_input: dict, tool_id: str = "tu_1"):
    return _MockMessage(
        content=[_MockBlock("tool_use", id=tool_id, name=tool_name, input=tool_input)],
        stop_reason="tool_use",
    )


def _make_end_turn_message(text: str):
    return _MockMessage(
        content=[_MockBlock("text", text=text)],
        stop_reason="end_turn",
    )


# --- _format_results ---


def test_format_results_empty():
    assert _format_results([]) == "No results found."


def test_format_results_includes_file_id_and_text():
    results = [{"file_id": 42, "text": "hello world", "score": 0.95}]
    formatted = _format_results(results)
    assert "file_id=42" in formatted
    assert "hello world" in formatted


def test_format_results_multiple_hits():
    results = [{"file_id": 1}, {"file_id": 2}]
    lines = _format_results(results).split("\n")
    assert len(lines) == 2


# --- _execute_tool (keyword search — no Qdrant needed) ---


def test_execute_tool_keyword_search(db_session):
    f = UploadedFile(
        filename="quarterly_report.pdf",
        modality=Modality.DOCUMENT,
        storage_path="/tmp/quarterly_report.pdf",
        size_bytes=2048,
        status=FileStatus.COMPLETED,
    )
    db_session.add(f)
    db_session.commit()

    result = _execute_tool(
        "search_by_keyword", {"keyword": "quarterly", "top_k": 5}, db_session
    )
    assert "quarterly_report.pdf" in result


def test_execute_tool_unknown_returns_error_string(db_session):
    result = _execute_tool("nonexistent_tool", {}, db_session)
    assert "Error" in result


# --- run_agent (mocked Anthropic client) ---


def test_run_agent_keyword_route(monkeypatch, db_session):
    """Agent routes to keyword search when the model calls search_by_keyword."""
    f = UploadedFile(
        filename="intel_briefing.pdf",
        modality=Modality.DOCUMENT,
        storage_path="/tmp/intel_briefing.pdf",
        size_bytes=1024,
        status=FileStatus.COMPLETED,
    )
    db_session.add(f)
    db_session.commit()

    responses = iter(
        [
            _make_tool_use_message("search_by_keyword", {"keyword": "intel"}),
            _make_end_turn_message("Found intel_briefing.pdf (file_id=1)."),
        ]
    )

    import app.services.agent as agent_module

    class _MockMessages:
        def create(self, **kwargs):
            return next(responses)

    class _MockClient:
        messages = _MockMessages()

    monkeypatch.setattr(agent_module, "_anthropic_client", _MockClient())

    result = run_agent(db_session, "Find files about intel")
    assert "search_by_keyword" in result["tool_calls"]
    assert "intel_briefing" in result["answer"]


def test_run_agent_end_turn_no_tools(monkeypatch, db_session):
    """Agent returns immediately when Claude gives a direct end_turn response."""
    import app.services.agent as agent_module

    class _MockMessages:
        def create(self, **kwargs):
            return _make_end_turn_message("I don't have information on that topic.")

    class _MockClient:
        messages = _MockMessages()

    monkeypatch.setattr(agent_module, "_anthropic_client", _MockClient())

    result = run_agent(db_session, "Tell me the weather today")
    assert result["tool_calls"] == []
    assert "information" in result["answer"]


def test_run_agent_document_search_route(monkeypatch, db_session):
    """Agent routes to document semantic search when the model calls search_documents."""
    responses = iter(
        [
            _make_tool_use_message("search_documents", {"query": "budget forecast"}),
            _make_end_turn_message("No relevant documents found for budget forecast."),
        ]
    )

    import app.services.agent as agent_module

    # Mock both the client and the underlying search to avoid Qdrant dependency
    monkeypatch.setattr(agent_module, "search_text", lambda query, top_k=5: [])

    class _MockMessages:
        def create(self, **kwargs):
            return next(responses)

    class _MockClient:
        messages = _MockMessages()

    monkeypatch.setattr(agent_module, "_anthropic_client", _MockClient())

    result = run_agent(db_session, "What is the budget forecast?")
    assert "search_documents" in result["tool_calls"]
