from dataclasses import dataclass
from typing import Literal


ActionKind = Literal["open_url", "open_app", "search_files", "create_text_file"]


@dataclass(frozen=True)
class PendingAction:
    kind: ActionKind
    description: str
    payload: dict


ALLOWED_ACTIONS: set[str] = {
    "open_url",
    "open_app",
    "search_files",
    "create_text_file",
}


def validate_action(action: PendingAction) -> None:
    if action.kind not in ALLOWED_ACTIONS:
        raise ValueError("هذا الإجراء غير مسموح به.")
    if not isinstance(action.payload, dict):
        raise ValueError("بيانات الإجراء غير صالحة.")
