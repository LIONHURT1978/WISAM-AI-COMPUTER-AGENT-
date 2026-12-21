import pytest

from core.llm import _validate_proposal


def test_rejects_shell_or_unknown_action():
    with pytest.raises(ValueError):
        _validate_proposal({"kind": "shell", "description": "run", "payload": {"command": "whoami"}})


def test_accepts_safe_notepad_action():
    action = _validate_proposal({
        "kind": "open_app", "description": "فتح المفكرة", "payload": {"app": "notepad"}
    })
    assert action is not None
    assert action.kind == "open_app"


def test_rejects_non_http_url():
    with pytest.raises(ValueError):
        _validate_proposal({
            "kind": "open_url", "description": "open", "payload": {"url": "file:///C:/secret"}
        })


def test_accepts_document_creation_proposal():
    action = _validate_proposal({
        "kind": "create_text_file", "description": "إنشاء ملف",
        "payload": {"filename": "note.txt", "content": "مرحبا"}
    })
    assert action is not None
    assert action.kind == "create_text_file"


def test_gemini_model_name_normalizes_retired_and_prefixed_names():
    from core.llm import _gemini_model_name
    assert _gemini_model_name("models/gemini-2.5-flash") == "gemini-3.5-flash-lite"
    assert _gemini_model_name("gemini-3.5-flash-lite") == "gemini-3.5-flash-lite"
