from dataclasses import dataclass
import json
from pathlib import Path

import keyring
from platformdirs import user_config_dir

SERVICE_NAME = "WISAM AI Computer Agent"
API_KEY_NAME = "provider_api_key"


@dataclass
class AppConfig:
    language: str = "ar"
    base_url: str = ""
    model: str = ""
    api_key: str = ""


def config_path() -> Path:
    folder = Path(user_config_dir(SERVICE_NAME, "WISAM AI"))
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "settings.json"


def load_config() -> AppConfig:
    path = config_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        try:
            api_key = keyring.get_password(SERVICE_NAME, API_KEY_NAME) or ""
        except Exception:
            api_key = ""
        saved_model = str(raw.get("model", ""))
        if saved_model.strip() in {"gemini-2.5-flash", "models/gemini-2.5-flash"}:
            saved_model = "gemini-3.5-flash-lite"
        return AppConfig(
            language=str(raw.get("language", "ar")),
            base_url=str(raw.get("base_url", "")),
            model=saved_model,
            api_key=api_key,
        )
    except (OSError, ValueError, TypeError):
        return AppConfig()


def save_config(config: AppConfig) -> None:
    path = config_path()
    payload = {"language": config.language, "base_url": config.base_url, "model": config.model}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if config.api_key.strip():
        keyring.set_password(SERVICE_NAME, API_KEY_NAME, config.api_key.strip())
    else:
        try:
            keyring.delete_password(SERVICE_NAME, API_KEY_NAME)
        except keyring.errors.PasswordDeleteError:
            pass
