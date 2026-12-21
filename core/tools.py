import os
import re
import subprocess
import webbrowser
from pathlib import Path

from core.safety import PendingAction, validate_action


SAFE_APPS = {
    "notepad": "notepad.exe",
    "المفكرة": "notepad.exe",
    "calculator": "calc.exe",
    "الحاسبة": "calc.exe",
    "explorer": "explorer.exe",
    "مستكشف الملفات": "explorer.exe",
}


def execute_action(action: PendingAction) -> str:
    validate_action(action)
    data = action.payload

    if action.kind == "open_url":
        url = str(data.get("url", "")).strip()
        if not re.fullmatch(r"https?://[^\s]+", url, flags=re.IGNORECASE):
            raise ValueError("الرابط غير صالح. استخدم رابطاً يبدأ بـ http أو https.")
        webbrowser.open(url)
        return f"تم فتح الرابط: {url}"

    if action.kind == "open_app":
        app_name = str(data.get("app", "")).strip().lower()
        executable = SAFE_APPS.get(app_name)
        if not executable:
            raise ValueError("هذا التطبيق غير موجود ضمن قائمة التطبيقات المسموح بها حالياً.")
        subprocess.Popen([executable], shell=False)
        return f"تم تشغيل: {app_name}"

    if action.kind == "search_files":
        query = str(data.get("query", "")).strip().lower()
        if not query or len(query) > 100:
            raise ValueError("اكتب كلمة بحث صحيحة.")
        home = Path.home()
        matches: list[str] = []
        for base in (home / "Desktop", home / "Documents", home / "Downloads"):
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

    if action.kind == "create_text_file":
        filename = Path(str(data.get("filename", "ملاحظة.txt")).strip()).name
        content = str(data.get("content", ""))
        if len(content) > 100_000:
            raise ValueError("المحتوى أكبر من الحد المسموح.")
        target_dir = Path.home() / "Documents" / "WISAM AI"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / filename
        if target.exists():
            raise FileExistsError("يوجد ملف بهذا الاسم. لم يتم استبداله.")
        target.write_text(content, encoding="utf-8")
        return f"تم إنشاء الملف: {target}"

    raise ValueError("نوع الإجراء غير مدعوم.")
