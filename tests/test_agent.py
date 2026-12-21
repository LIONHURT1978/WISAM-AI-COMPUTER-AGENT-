from core.agent import Agent
from core.config import AppConfig
from core.safety import PendingAction, validate_action


def make_agent() -> Agent:
    return Agent(AppConfig())


def test_arabic_app_request_creates_approval_action() -> None:
    result = make_agent().handle("افتح المفكرة")
    assert result.action is not None
    assert result.action.kind == "open_app"
    assert result.action.payload["app"] == "المفكرة"


def test_website_request_creates_approval_action() -> None:
    result = make_agent().handle("افتح موقع https://example.com")
    assert result.action is not None
    assert result.action.kind == "open_url"
    assert result.action.payload["url"] == "https://example.com"


def test_search_request_creates_approval_action() -> None:
    result = make_agent().handle("ابحث عن ملف التقرير")
    assert result.action is not None
    assert result.action.kind == "search_files"
    assert result.action.payload["query"] == "التقرير"


def test_unknown_request_does_not_execute_anything() -> None:
    result = make_agent().handle("رتب كل ملفاتي")
    assert result.action is None
    assert "قيد التطوير" in result.message


def test_safety_rejects_unknown_action() -> None:
    action = PendingAction("delete_files", "حذف الملفات", {})
    try:
        validate_action(action)
    except ValueError:
        return
    raise AssertionError("Unknown action should be rejected")


def test_combined_notepad_and_typing_request_is_routed_to_ai_planner() -> None:
    result = make_agent().handle("افتح المفكرة واكتب أهلاً وسام")
    assert result.action is None
    assert "خطوات" in result.message
