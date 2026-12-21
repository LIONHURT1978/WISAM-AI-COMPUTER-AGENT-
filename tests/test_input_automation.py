import pytest

from core.safety import PendingAction, validate_action


def test_allows_limited_text_typing():
    validate_action(PendingAction("type_text", "كتابة نص", {"text": "مرحبا"}))


def test_rejects_long_text_typing():
    with pytest.raises(ValueError):
        validate_action(PendingAction("type_text", "كتابة", {"text": "x" * 2001}))


def test_allows_only_safe_hotkeys():
    validate_action(PendingAction("hotkey", "نسخ", {"keys": ["ctrl", "c"]}))
    with pytest.raises(ValueError):
        validate_action(PendingAction("hotkey", "أمر غير آمن", {"keys": ["alt", "f4"]}))


def test_rejects_arbitrary_key_press():
    with pytest.raises(ValueError):
        validate_action(PendingAction("press_key", "مفتاح", {"key": "delete"}))


def test_mouse_click_requires_integer_coordinates():
    validate_action(PendingAction("mouse_click", "نقرة", {"x": 100, "y": 200}))
    with pytest.raises(ValueError):
        validate_action(PendingAction("mouse_click", "نقرة", {"x": "100", "y": 200}))



def test_type_text_keeps_clipboard_until_paste_is_processed(monkeypatch):
    import core.tools as tools

    events = []
    clipboard = {"value": "previous clipboard"}

    monkeypatch.setattr(tools.pyperclip, "paste", lambda: clipboard["value"])
    monkeypatch.setattr(
        tools.pyperclip,
        "copy",
        lambda value: (events.append(("copy", value)), clipboard.__setitem__("value", value)),
    )
    monkeypatch.setattr(
        tools.pyautogui,
        "hotkey",
        lambda *keys: events.append(("hotkey", keys)),
    )
    monkeypatch.setattr(tools.time, "sleep", lambda seconds: events.append(("sleep", seconds)))

    result = tools.execute_action(
        PendingAction("type_text", "كتابة نص عربي", {"text": "مرحباً وسام"})
    )

    assert result == "تم لصق النص في النافذة النشطة."
    assert events == [
        ("copy", "مرحباً وسام"),
        ("sleep", 0.25),
        ("hotkey", ("ctrl", "v")),
        ("sleep", 1.5),
        ("copy", "previous clipboard"),
    ]
