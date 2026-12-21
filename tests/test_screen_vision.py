import base64

import pytest

from core.llm import _build_user_content, _validate_proposal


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
    raw = {
        "kind": "mouse_click",
        "description": "انقر على زر الإعدادات",
        "payload": {"x": 400, "y": 250},
    }
    action = _validate_proposal(
        raw, screenshot_size=(800, 500), screen_size=(1600, 1000)
    )
    assert action.payload == {"x": 800, "y": 500}


def test_visual_click_is_rejected_without_approved_screenshot_context():
    raw = {
        "kind": "mouse_click",
        "description": "نقرة",
        "payload": {"x": 40, "y": 25},
    }
    with pytest.raises(ValueError):
        _validate_proposal(raw)


def test_visual_click_rejects_coordinates_outside_screenshot():
    raw = {
        "kind": "mouse_click",
        "description": "نقرة",
        "payload": {"x": 800, "y": 500},
    }
    with pytest.raises(ValueError):
        _validate_proposal(
            raw, screenshot_size=(800, 500), screen_size=(1600, 1000)
        )
