from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse
import re


ActionKind = Literal["open_url", "open_app", "search_files", "create_text_file", "open_file", "type_text", "press_key", "hotkey", "mouse_click"]


@dataclass(frozen=True)
class PendingAction:
    kind: ActionKind
    description: str
    payload: dict


ALLOWED_ACTIONS: set[str] = {
    "open_url", "open_app", "search_files", "create_text_file", "open_file",
    "type_text", "press_key", "hotkey", "mouse_click",
}
SAFE_APPS = {
    "notepad", "المفكرة", "calculator", "الحاسبة", "explorer", "مستكشف الملفات",
}


def _text(value: object, field: str, limit: int, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"حقل {field} غير صالح.")
    if not allow_empty and not value.strip():
        raise ValueError(f"حقل {field} لا يمكن أن يكون فارغاً.")
    return value


def validate_action(action: PendingAction) -> None:
    if not isinstance(action, PendingAction) or action.kind not in ALLOWED_ACTIONS:
        raise ValueError("هذا الإجراء غير مسموح به.")
    _text(action.description, "description", 300)
    if not isinstance(action.payload, dict):
        raise ValueError("بيانات الإجراء غير صالحة.")

    schemas = {
        "open_url": {"url"},
        "open_app": {"app"},
        "search_files": {"query"},
        "create_text_file": {"filename", "content"},
        "open_file": {"path"},
        "type_text": {"text"},
        "press_key": {"key"},
        "hotkey": {"keys"},
        "mouse_click": {"x", "y"},
    }
    if set(action.payload) != schemas[action.kind]:
        raise ValueError("حقول الإجراء لا تطابق الحقول المسموحة.")

    data = action.payload
    if action.kind == "open_url":
        url = _text(data["url"], "url", 2048)
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or re.search(r"\s", url):
            raise ValueError("يسمح فقط بروابط HTTP وHTTPS الصحيحة.")
    elif action.kind == "open_app":
        app = _text(data["app"], "app", 40)
        if app not in SAFE_APPS:
            raise ValueError("التطبيق غير موجود ضمن القائمة الآمنة.")
    elif action.kind == "search_files":
        _text(data["query"], "query", 100)
    elif action.kind == "create_text_file":
        filename = _text(data["filename"], "filename", 120)
        if filename in {".", ".."} or Path(filename).name != filename or any(c in filename for c in '<>:"/\\|?*'):
            raise ValueError("اسم الملف غير صالح.")
        _text(data["content"], "content", 100_000, allow_empty=True)
    elif action.kind == "type_text":
        _text(data["text"], "text", 2000)
    elif action.kind == "press_key":
        if _text(data["key"], "key", 20).lower() not in {
            "enter", "tab", "esc", "escape", "space", "up", "down",
            "left", "right", "home", "end", "pageup", "pagedown",
        }:
            raise ValueError("هذا المفتاح غير موجود ضمن قائمة المفاتيح الآمنة.")
    elif action.kind == "hotkey":
        keys = data["keys"]
        allowed = {
            ("ctrl", "a"), ("ctrl", "c"), ("ctrl", "v"), ("ctrl", "x"),
            ("ctrl", "s"), ("ctrl", "f"), ("ctrl", "z"), ("ctrl", "y"),
            ("alt", "tab"),
        }
        if not isinstance(keys, list) or tuple(k.lower() for k in keys if isinstance(k, str)) not in allowed or len(keys) != 2:
            raise ValueError("اختصار لوحة المفاتيح غير مسموح به.")
    elif action.kind == "mouse_click":
        x, y = data["x"], data["y"]
        if type(x) is not int or type(y) is not int or not (0 <= x <= 32767 and 0 <= y <= 32767):
            raise ValueError("إحداثيات النقر غير صالحة.")
    elif action.kind == "open_file":
        raw_path = _text(data["path"], "path", 2048)
        try:
            candidate = Path(raw_path).expanduser().resolve(strict=True)
        except (OSError, RuntimeError):
            raise ValueError("الملف المحدد غير موجود أو لا يمكن الوصول إليه.") from None
        if not candidate.is_file():
            raise ValueError("المسار المحدد ليس ملفاً عادياً.")
        home = Path.home()
        allowed_roots = [(home / name).resolve() for name in ("Desktop", "Documents", "Downloads")]
        if not any(candidate == root or root in candidate.parents for root in allowed_roots):
            raise ValueError("يسمح بفتح الملفات من سطح المكتب والمستندات والتنزيلات فقط.")


def is_safe_sequence_newline(actions: list[PendingAction], index: int) -> bool:
    """Allow Enter only as a line break between two explicit typing steps."""
    if not isinstance(actions, list) or not (0 < index < len(actions) - 1):
        return False
    current, previous, following = actions[index], actions[index - 1], actions[index + 1]
    return (
        isinstance(current, PendingAction)
        and current.kind == "press_key"
        and str(current.payload.get("key", "")).lower() == "enter"
        and isinstance(previous, PendingAction)
        and previous.kind == "type_text"
        and isinstance(following, PendingAction)
        and following.kind == "type_text"
    )
