import base64

import pytest

from core.llm import _build_user_content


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
