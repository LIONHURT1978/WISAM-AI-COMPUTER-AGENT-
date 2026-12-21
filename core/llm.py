import json
from pathlib import Path
from urllib.parse import urlparse
import re

import httpx

from core.config import AppConfig
from core.safety import PendingAction, validate_action

SYSTEM_PROMPT = """You are WISAM AI, an Arabic Windows desktop assistant.
Return ONLY valid JSON with keys: message (string), action (object or null).
An action must have exactly keys kind, description, payload.
Allowed kinds and payloads:
- open_url: {"url":"https://..."}
- open_app: {"app":"notepad"|"المفكرة"|"calculator"|"الحاسبة"|"explorer"|"مستكشف الملفات"}
- search_files: {"query":"..."}
- create_text_file: {"filename":"name.txt","content":"..."}
- open_file: {"path":"full path to an existing file inside the user's Desktop, Documents, or Downloads folder"}
- type_text: {"text":"text to type in the currently focused window"}
- press_key: {"key":"enter"|"tab"|"esc"|"space"|"up"|"down"|"left"|"right"|"home"|"end"|"pageup"|"pagedown"}
- hotkey: {"keys":["ctrl","c"]} (only common allowlisted shortcuts)
- mouse_click: {"x":integer,"y":integer} for one left click; only when the user explicitly gives coordinates
Typing and clicking affect the currently focused screen. Never invent mouse coordinates.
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
    if not isinstance(kind, str) or not isinstance(description, str) or not isinstance(payload, dict):
        raise ValueError("بيانات الإجراء المقترح غير صالحة.")
    action = PendingAction(kind, description, payload)
    validate_action(action)
    return action


def ask_model(config: AppConfig, user_text: str) -> tuple[str, PendingAction | None]:
    if not config.base_url.strip() or not config.model.strip() or not config.api_key.strip():
        raise RuntimeError("للاستخدام الذكي، افتح الإعدادات وأدخل عنوان الخدمة واسم النموذج ومفتاح API.")
    base = config.base_url.strip().rstrip("/")
    endpoint = base if base.endswith("/chat/completions") else base + "/chat/completions"
    parsed_endpoint = urlparse(endpoint)
    if parsed_endpoint.scheme not in {"http", "https"} or not parsed_endpoint.netloc:
        raise ValueError("عنوان API يجب أن يبدأ بـ http:// أو https://")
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
    if not isinstance(parsed, dict) or set(parsed) != {"message", "action"} or not isinstance(parsed.get("message"), str):
        raise ValueError("لم يُرجع نموذج الذكاء الاصطناعي رداً بالتنسيق المطلوب.")
    return parsed["message"][:2000], _validate_proposal(parsed.get("action"))
