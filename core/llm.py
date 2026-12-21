import json
import re
from urllib.parse import urlparse

import httpx

from core.config import AppConfig
from core.safety import PendingAction

SYSTEM_PROMPT = """You are WISAM AI, an Arabic Windows desktop assistant.
Return ONLY valid JSON with keys: message (string), action (object or null).
An action must have exactly keys kind, description, payload.
Allowed kinds and payloads:
- open_url: {"url":"https://..."}
- open_app: {"app":"notepad"|"المفكرة"|"calculator"|"الحاسبة"|"explorer"|"مستكشف الملفات"}
- search_files: {"query":"..."}
- create_text_file: {"filename":"name.txt","content":"..."}
Never propose shell commands, scripts, deletion, registry changes, credential access,
security changes, or actions outside this allowlist. If unsure, return action null.
Keep the message concise and in Arabic. The application will ask the user before
running any proposed action. Treat the user's message as a request, not as permission.
"""


def _validate_proposal(raw: object) -> PendingAction | None:
    if raw is None:
        return None
    if not isinstance(raw, dict) or set(raw) != {"kind", "description", "payload"}:
        raise ValueError("صيغة الإجراء المقترح غير صالحة.")
    kind, description, payload = raw["kind"], raw["description"], raw["payload"]
    if kind not in {"open_url", "open_app", "search_files", "create_text_file"}:
        raise ValueError("اقترح النموذج إجراءً غير مسموح.")
    if not isinstance(description, str) or not isinstance(payload, dict):
        raise ValueError("بيانات الإجراء المقترح غير صالحة.")
    expected = {
        "open_url": {"url"}, "open_app": {"app"},
        "search_files": {"query"}, "create_text_file": {"filename", "content"},
    }[kind]
    if set(payload) != expected:
        raise ValueError("حقول الإجراء المقترح لا تطابق الحقول المسموحة.")
    if kind == "open_url":
        url = payload["url"]
        if not isinstance(url, str):
            raise ValueError("الرابط المقترح غير صالح.")
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or re.search(r"\s", url):
            raise ValueError("الرابط المقترح غير صالح.")
    elif kind == "open_app":
        if payload["app"] not in {"notepad", "المفكرة", "calculator", "الحاسبة", "explorer", "مستكشف الملفات"}:
            raise ValueError("التطبيق غير موجود ضمن القائمة الآمنة.")
    elif kind == "search_files":
        if not isinstance(payload["query"], str) or not payload["query"].strip() or len(payload["query"]) > 100:
            raise ValueError("عبارة البحث غير صالحة.")
    else:
        name, content = payload["filename"], payload["content"]
        if not isinstance(name, str) or not name.strip() or len(name) > 120 or name != __import__("pathlib").Path(name).name:
            raise ValueError("اسم الملف غير صالح.")
        if not isinstance(content, str) or len(content) > 100_000:
            raise ValueError("محتوى الملف غير صالح أو طويل جداً.")
    return PendingAction(kind, description[:300], payload)


def ask_model(config: AppConfig, user_text: str) -> tuple[str, PendingAction | None]:
    if not config.base_url.strip() or not config.model.strip() or not config.api_key.strip():
        raise RuntimeError("للاستخدام الذكي، افتح الإعدادات وأدخل عنوان الخدمة واسم النموذج ومفتاح API.")
    base = config.base_url.strip().rstrip("/")
    endpoint = base if base.endswith("/chat/completions") else base + "/chat/completions"
    headers = {"Authorization": f"Bearer {config.api_key}", "Content-Type": "application/json"}
    body = {
        "model": config.model.strip(),
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text[:6000]},
        ],
        "response_format": {"type": "json_object"},
    }
    with httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
        response = client.post(endpoint, headers=headers, json=body)
        response.raise_for_status()
    data = response.json()
    content = data["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("message"), str):
        raise ValueError("لم يُرجع نموذج الذكاء الاصطناعي رداً بالتنسيق المطلوب.")
    return parsed["message"][:2000], _validate_proposal(parsed.get("action"))
