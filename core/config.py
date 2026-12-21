from dataclasses import dataclass
import json
from pathlib import Path

from platformdirs import user_config_dir


@dataclass
class AppConfig:
    language: str = "ar"
    base_url: str = ""
    model: str = ""
    api_key: str = ""


def config_path() -> Path:
    folder = Path(user_config_dir("WISAM AI Computer Agent", "WISAM AI"))
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "settings.json"


def load_config() -> AppConfig:
    path = config_path()
    if not path.exists():
        return AppConfig()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return AppConfig(
            language=str(raw.get("language", "ar")),
            base_url=str(raw.get("base_url", "")),
            model=str(raw.get("model", "")),
            api_key=str(raw.get("api_key", "")),
        )
    except (OSError, ValueError, TypeError):
        return AppConfig()


def save_config(config: AppConfig) -> None:
    path = config_path()
    payload = {
        "language": config.language,
        "base_url": config.base_url,
        "model": config.model,
        "api_key": config.api_key,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
