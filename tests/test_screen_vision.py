import base64
import json

import httpx
import pytest

from core.config import AppConfig
from core.safety import PendingAction, is_safe_sequence_newline
from core.llm import (
    _ask_gemini, _build_user_content, _parse_json_response, _raise_provider_error,
    _validate_proposal, ask_model,
)


def test_text_only_request_keeps_plain_text_content():
    assert _build_user_content("اشرح الشاشة") == "اشرح الشاشة"


def test_screenshot_request_encodes_png_as_data_url():
    content = _build_user_content("حلل الصورة", b"fake-png-bytes")
    assert content[0] == {"type": "text", "text": "حلل الصورة"}
    image_url = content[1]["image_url"]["url"]
    assert image_url.startswith("data:image/png;base64,")
    assert base64.b64decode(image_url.split(",", 1)[1]) == b"fake-png-bytes"


def test_rejects_empty_screenshot():
    with pytest.raises(ValueError):
        _build_user_content("حلل الصورة", b"")


def test_rejects_oversized_screenshot():
    with pytest.raises(ValueError):
        _build_user_content("حلل الصورة", b"x" * (8 * 1024 * 1024 + 1))


def test_visual_click_coordinates_scale_to_physical_screen():
    raw = {"kind": "mouse_click", "description": "انقر على زر الإعدادات", "payload": {"x": 400, "y": 250}}
    action = _validate_proposal(raw, screenshot_size=(800, 500), screen_size=(1600, 1000))
    assert action.payload == {"x": 800, "y": 500}


def test_visual_click_is_rejected_without_approved_screenshot_context():
    raw = {"kind": "mouse_click", "description": "نقرة", "payload": {"x": 40, "y": 25}}
    with pytest.raises(ValueError):
        _validate_proposal(raw)


def test_visual_click_rejects_coordinates_outside_screenshot():
    raw = {"kind": "mouse_click", "description": "نقرة", "payload": {"x": 800, "y": 500}}
    with pytest.raises(ValueError):
        _validate_proposal(raw, screenshot_size=(800, 500), screen_size=(1600, 1000))


def test_parse_json_response_requires_expected_schema():
    assert _parse_json_response('{"message":"مرحبا","action":null}') == {"message": "مرحبا", "action": None}
    with pytest.raises(ValueError):
        _parse_json_response('{"message":"bad"}')


def test_gemini_payload_supports_image_bytes(monkeypatch):
    captured = {}

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": '{"message":"تم","action":null}'}]}}]}

    class FakeClient:
        def __init__(self, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def post(self, endpoint, headers, json):
            captured.update(endpoint=endpoint, headers=headers, body=json)
            return FakeResponse()

    monkeypatch.setattr(httpx, "Client", FakeClient)
    content = _ask_gemini(
        AppConfig(base_url="https://generativelanguage.googleapis.com/v1beta", model="gemini-2.5-flash", api_key="secret"),
        "حلل الشاشة", b"png-data", timeout=httpx.Timeout(10),
    )
    assert content == '{"message":"تم","action":null}'
    assert captured["endpoint"].endswith("/models/gemini-3.5-flash-lite:generateContent")
    assert captured["headers"]["x-goog-api-key"] == "secret"
    parts = captured["body"]["contents"][0]["parts"]
    assert parts[0]["text"] == "حلل الشاشة"
    assert parts[1]["inline_data"]["mime_type"] == "image/png"
    assert base64.b64decode(parts[1]["inline_data"]["data"]) == b"png-data"
    assert captured["body"]["generation_config"]["response_mime_type"] == "application/json"


def test_gemini_text_only_request_uses_generate_content(monkeypatch):
    captured = {}

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": '{"message":"أهلاً","action":null}'}]}}]}

    class FakeClient:
        def __init__(self, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def post(self, endpoint, headers, json):
            captured.update(endpoint=endpoint, headers=headers, body=json)
            return FakeResponse()

    monkeypatch.setattr(httpx, "Client", FakeClient)
    cfg = AppConfig(
        base_url="https://generativelanguage.googleapis.com/v1beta",
        model="gemini-2.5-flash",
        api_key="secret",
    )
    result = ask_model(cfg, "مرحبا")
    assert result == ("أهلاً", None)
    assert captured["headers"]["x-goog-api-key"] == "secret"


def test_provider_429_has_clear_arabic_message():
    response = httpx.Response(429, request=httpx.Request("POST", "https://example.com"))
    with pytest.raises(RuntimeError, match="تجاوزت حد الاستخدام المجاني"):
        _raise_provider_error(response)


def test_validates_ordered_multi_step_action_plan():
    raw = [
        {"kind": "open_app", "description": "فتح المفكرة", "payload": {"app": "notepad"}},
        {"kind": "type_text", "description": "كتابة النص", "payload": {"text": "أهلاً وسام"}},
    ]
    actions = _validate_proposal(raw)
    assert [action.kind for action in actions] == ["open_app", "type_text"]


def test_allows_multi_step_plan_up_to_ten_actions():
    raw = [{"kind": "search_files", "description": "بحث", "payload": {"query": "report"}}] * 10
    assert len(_validate_proposal(raw)) == 10


def test_rejects_multi_step_plan_with_more_than_ten_actions():
    with pytest.raises(ValueError):
        _validate_proposal([None] * 11)


def test_enter_between_two_typing_steps_is_a_safe_line_break():
    actions = [
        PendingAction("type_text", "كتابة السطر الأول", {"text": "مرحبا"}),
        PendingAction("press_key", "الانتقال إلى السطر التالي", {"key": "enter"}),
        PendingAction("type_text", "كتابة السطر الثاني", {"text": "وسام"}),
    ]
    assert is_safe_sequence_newline(actions, 1)


def test_enter_outside_two_typing_steps_is_not_auto_approved():
    actions = [
        PendingAction("open_app", "فتح المفكرة", {"app": "notepad"}),
        PendingAction("press_key", "Enter", {"key": "enter"}),
        PendingAction("type_text", "كتابة نص", {"text": "وسام"}),
    ]
    assert not is_safe_sequence_newline(actions, 1)
