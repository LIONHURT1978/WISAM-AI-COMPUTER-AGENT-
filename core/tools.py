import os
import re
import subprocess
import time
import webbrowser
from pathlib import Path

import pyautogui
import pyperclip

from core.safety import PendingAction, validate_action


pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.15

SAFE_APPS = {
    "notepad": "notepad.exe",
    "المفكرة": "notepad.exe",
    "calculator": "calc.exe",
    "الحاسبة": "calc.exe",
    "explorer": "explorer.exe",
    "مستكشف الملفات": "explorer.exe",
}


def _allowed_user_folders() -> list[Path]:
    home = Path.home()
    return [(home / name).resolve() for name in ("Desktop", "Documents", "Downloads")]


def _resolve_user_file(raw_path: str) -> Path:
    candidate = Path(raw_path).expanduser().resolve(strict=True)
    if not candidate.is_file():
        raise ValueError("المسار المحدد ليس ملفاً عادياً.")
    if not any(candidate == root or root in candidate.parents for root in _allowed_user_folders()):
        raise ValueError("يسمح بفتح الملفات من سطح المكتب والمستندات والتنزيلات فقط.")
    return candidate


def execute_action(action: PendingAction) -> str:
    validate_action(action)
    data = action.payload

    if action.kind == "open_url":
        url = data["url"].strip()
        if not re.fullmatch(r"https?://[^\s]+", url, flags=re.IGNORECASE):
            raise ValueError("الرابط غير صالح. استخدم رابطاً يبدأ بـ http أو https.")
        webbrowser.open(url)
        return f"تم فتح الرابط: {url}"

    if action.kind == "open_app":
        app_name = data["app"].strip().lower()
        executable = SAFE_APPS.get(app_name)
        if not executable:
            raise ValueError("هذا التطبيق غير موجود ضمن قائمة التطبيقات المسموح بها حالياً.")
        subprocess.Popen([executable], shell=False)
        return f"تم تشغيل: {app_name}"

    if action.kind == "search_files":
        query = data["query"].strip().lower()
        home = Path.home()
        matches: list[str] = []
        for base in _allowed_user_folders():
            if not base.exists():
                continue
            try:
                for item in base.rglob("*"):
                    if query in item.name.lower():
                        matches.append(str(item))
                        if len(matches) >= 50:
                            break
            except (PermissionError, OSError):
                continue
            if len(matches) >= 50:
                break
        return "لم يتم العثور على نتائج." if not matches else "\n".join(matches)

    if action.kind == "open_file":
        target = _resolve_user_file(data["path"])
        if os.name == "nt":
            os.startfile(str(target))
        else:
            raise RuntimeError("فتح الملفات بهذه الأداة مدعوم حالياً على Windows فقط.")
        return f"تم فتح الملف: {target}"

    if action.kind == "create_text_file":
        filename = data["filename"]
        content = data["content"]
        target_dir = Path.home() / "Documents" / "WISAM AI"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / filename
        if target.exists():
            raise FileExistsError("يوجد ملف بهذا الاسم. لم يتم استبداله.")
        target.write_text(content, encoding="utf-8")
        return f"تم إنشاء الملف: {target}"

    if action.kind == "type_text":
        # Arabic/Unicode text is pasted through the Windows clipboard.
        # Verify the clipboard contents and allow the target window to process Ctrl+V.
        text_to_type = data["text"]
        try:
            previous_clipboard = pyperclip.paste()
        except Exception:
            previous_clipboard = None
        pyperclip.copy(text_to_type)
        try:
            time.sleep(0.25)
            if pyperclip.paste() != text_to_type:
                pyperclip.copy(text_to_type)
                time.sleep(0.25)
            if pyperclip.paste() != text_to_type:
                raise RuntimeError("تعذر وضع النص المطلوب في الحافظة؛ لم يتم إرسال اختصار اللصق.")
            pyautogui.hotkey("ctrl", "v")
            # Clipboard reads by Notepad and other Windows apps can be delayed.
            time.sleep(1.5)
        finally:
            if previous_clipboard is not None:
                pyperclip.copy(previous_clipboard)
        return "تم إرسال النص إلى النافذة النشطة عبر اللصق."

    if action.kind == "press_key":
        key = "esc" if data["key"].lower() == "escape" else data["key"].lower()
        pyautogui.press(key)
        return f"تم الضغط على المفتاح: {key}"

    if action.kind == "hotkey":
        pyautogui.hotkey(*[key.lower() for key in data["keys"]])
        return f"تم تنفيذ اختصار لوحة المفاتيح: {' + '.join(data['keys'])}"

    if action.kind == "mouse_click":
        width, height = pyautogui.size()
        x, y = data["x"], data["y"]
        if x >= width or y >= height:
            raise ValueError(f"الإحداثيات خارج مساحة الشاشة الحالية ({width}×{height}).")
        pyautogui.click(x=x, y=y, clicks=1, button="left")
        return f"تم النقر مرة واحدة عند الإحداثيات ({x}, {y})."

    raise ValueError("نوع الإجراء غير مدعوم.")
