from dataclasses import dataclass

from core.config import AppConfig
from core.safety import PendingAction
from core.tools import execute_action


@dataclass
class AgentResult:
    message: str
    action: PendingAction | None = None


class Agent:
    """First milestone: restricted Arabic intent routing."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._stop_requested = False

    def handle(self, prompt: str) -> AgentResult:
        self._stop_requested = False
        text = prompt.strip()
        lowered = text.lower()

        if any(word in lowered for word in ("افتح موقع", "افتح الرابط", "open website", "open url")):
            candidate = text.split()[-1].strip()
            if not candidate.startswith(("http://", "https://")):
                candidate = "https://" + candidate
            return AgentResult(
                "سأفتح الرابط بعد موافقتك.",
                PendingAction("open_url", f"فتح الموقع {candidate}", {"url": candidate}),
            )

        app_aliases = {
            "المفكرة": "المفكرة",
            "notepad": "notepad",
            "الحاسبة": "الحاسبة",
            "calculator": "calculator",
            "مستكشف الملفات": "مستكشف الملفات",
            "explorer": "explorer",
        }
        # Route combined launch-and-type requests to the AI planner; the local
        # shortcut handler otherwise returns after launching the application.
        asks_to_type = any(word in lowered for word in ("اكتب", "واكتب", "type", "write"))
        asks_to_open_app = any(alias in lowered for alias in app_aliases)
        if asks_to_type and asks_to_open_app:
            return AgentResult("سأخطط لفتح التطبيق ثم الكتابة داخله، وسأطلب موافقتك على كل خطوة.")

        for alias, app in app_aliases.items():
            if alias in lowered:
                return AgentResult(
                    f"سأشغّل {app} بعد موافقتك.",
                    PendingAction("open_app", f"تشغيل التطبيق: {app}", {"app": app}),
                )

        if "ابحث عن ملف" in text or "ابحث عن" in text or "search files" in lowered:
            query = text.replace("ابحث عن ملف", "").replace("ابحث عن", "").strip()
            if not query:
                return AgentResult("اكتب اسم الملف أو جزءاً منه لأبحث في سطح المكتب والمستندات والتنزيلات.")
            return AgentResult(
                "سأبحث في مجلدات سطح المكتب والمستندات والتنزيلات بعد موافقتك.",
                PendingAction("search_files", f"البحث عن الملفات التي تحتوي على: {query}", {"query": query}),
            )

        return AgentResult(
            "أستطيع حالياً فتح مواقع محددة، وتشغيل المفكرة أو الحاسبة أو مستكشف الملفات، "
            "والبحث عن الملفات. ربط نموذج الذكاء الاصطناعي وتنفيذ المهام متعددة الخطوات عند ضبط إعدادات API."
        )

    def execute(self, action: PendingAction) -> str:
        if self._stop_requested:
            return "تم إلغاء الإجراء قبل التنفيذ."
        return execute_action(action)

    def request_stop(self) -> None:
        self._stop_requested = True
