import pytest

from core.safety import PendingAction, validate_action


def test_rejects_extra_payload_fields():
    with pytest.raises(ValueError):
        validate_action(PendingAction("open_app", "تشغيل المفكرة", {"app": "notepad", "command": "calc"}))


def test_rejects_unknown_application():
    with pytest.raises(ValueError):
        validate_action(PendingAction("open_app", "تشغيل", {"app": "powershell"}))


def test_rejects_path_traversal_filename():
    with pytest.raises(ValueError):
        validate_action(PendingAction("create_text_file", "إنشاء", {"filename": "../x.txt", "content": "x"}))


def test_rejects_local_file_url():
    with pytest.raises(ValueError):
        validate_action(PendingAction("open_url", "فتح", {"url": "file:///C:/secret"}))


def test_accepts_empty_text_file():
    validate_action(PendingAction("create_text_file", "إنشاء ملف", {"filename": "empty.txt", "content": ""}))


def test_open_file_requires_exact_path_payload():
    with pytest.raises(ValueError):
        validate_action(PendingAction("open_file", "فتح ملف", {"path": "C:/Users/test/a.txt", "other": "x"}))
