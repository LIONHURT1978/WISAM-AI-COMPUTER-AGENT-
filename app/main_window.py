from PySide6.QtCore import QThread, Signal, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QTextEdit, QVBoxLayout, QWidget
)

from app.settings_dialog import SettingsDialog
from core.agent import Agent
from core.config import load_config, save_config
from core.llm import ask_model
import pyautogui


class AIWorker(QThread):
    completed = Signal(str, object)
    failed = Signal(str)

    def __init__(self, config, prompt: str) -> None:
        super().__init__()
        self.config = config
        self.prompt_text = prompt

    def run(self) -> None:
        try:
            message, action = ask_model(self.config, self.prompt_text)
            self.completed.emit(message, action)
        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.config = load_config()
        self.agent = Agent(self.config)
        self.worker = None
        self.setWindowTitle("WISAM AI | وكيل الحاسوب")
        self.resize(980, 680)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        root = QWidget()
        layout = QVBoxLayout(root)
        heading = QLabel("WISAM AI — وكيل الذكاء الاصطناعي للحاسوب")
        heading.setStyleSheet("font-size: 22px; font-weight: 700; padding: 8px;")
        layout.addWidget(heading)

        top = QHBoxLayout()
        self.status = QLabel("جاهز. اكتب ما تريد إنجازه.")
        self.status.setStyleSheet("color: #64748b; padding: 4px;")
        top.addWidget(self.status, 1)
        settings = QPushButton("إعدادات الذكاء الاصطناعي")
        settings.clicked.connect(self.open_settings)
        top.addWidget(settings)
        layout.addLayout(top)

        self.conversation = QTextEdit()
        self.conversation.setReadOnly(True)
        self.conversation.setPlaceholderText("ستظهر المحادثة هنا...")
        layout.addWidget(self.conversation, 1)

        row = QHBoxLayout()
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText("مثال: افتح موقع GitHub أو أنشئ ملفاً...")
        self.prompt.returnPressed.connect(self.submit_prompt)
        row.addWidget(self.prompt, 1)
        self.voice_button = QPushButton("🎙 إملاء صوتي")
        self.voice_button.setToolTip("يفتح الإملاء الصوتي المدمج في Windows (Win + H) داخل مربع الكتابة.")
        self.voice_button.clicked.connect(self.start_windows_dictation)
        row.addWidget(self.voice_button)
        self.send_button = QPushButton("إرسال")
        self.send_button.clicked.connect(self.submit_prompt)
        row.addWidget(self.send_button)
        layout.addLayout(row)

        stop = QPushButton("إيقاف")
        stop.clicked.connect(self.stop_agent)
        layout.addWidget(stop)

        self.setCentralWidget(root)
        self.append_message("النظام", "مرحباً! أنا WISAM AI. سأعرض عليك أي إجراء قبل تنفيذه.")

    def append_message(self, speaker: str, message: str) -> None:
        safe = (message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        self.conversation.append(f"<b>{speaker}:</b> {safe}")

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.config, self)
        if dialog.exec():
            base_url, model, api_key = dialog.values()
            self.config.base_url = base_url
            self.config.model = model
            self.config.api_key = api_key
            try:
                save_config(self.config)
                self.append_message("النظام", "تم حفظ الإعدادات محلياً. مفتاح API محفوظ في مخزن بيانات اعتماد النظام.")
                self.status.setText("تم حفظ الإعدادات.")
            except Exception as exc:
                QMessageBox.critical(self, "تعذر حفظ الإعدادات", f"لم يتم حفظ الإعدادات: {exc}")

    def start_windows_dictation(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        self.prompt.setFocus()
        QApplication.processEvents()
        QTimer.singleShot(250, lambda: pyautogui.hotkey("win", "h"))
        self.status.setText("الإملاء الصوتي من Windows جاهز. تحدث، ثم اضغط إرسال.")

    def submit_prompt(self) -> None:
        text = self.prompt.text().strip()
        if not text or (self.worker is not None and self.worker.isRunning()):
            return
        self.prompt.clear()
        self.append_message("أنت", text)
        result = self.agent.handle(text)
        if result.action is not None:
            self.append_message("WISAM AI", result.message)
            self.confirm_action(result.action)
            return
        if self.config.base_url.strip() and self.config.model.strip() and self.config.api_key.strip():
            self.status.setText("يفكر WISAM AI...")
            self.send_button.setEnabled(False)
            self.worker = AIWorker(self.config, text)
            self.worker.completed.connect(self.on_ai_completed)
            self.worker.failed.connect(self.on_ai_failed)
            self.worker.finished.connect(self.on_worker_finished)
            self.worker.start()
        else:
            self.append_message("WISAM AI", result.message)

    def on_ai_completed(self, message: str, action: object) -> None:
        self.append_message("WISAM AI", message)
        if action is not None:
            self.confirm_action(action)

    def on_ai_failed(self, error: str) -> None:
        self.append_message("خطأ", f"تعذر الاتصال بنموذج الذكاء الاصطناعي: {error}")
        self.append_message("النظام", "تحقق من عنوان API واسم النموذج ومفتاح API والاتصال بالإنترنت.")

    def on_worker_finished(self) -> None:
        self.send_button.setEnabled(True)
        self.status.setText("جاهز لاستقبال طلب جديد.")
        self.worker = None

    def confirm_action(self, action) -> None:
        answer = QMessageBox.question(
            self, "تأكيد تنفيذ الإجراء",
            f"{action.description}

تنبيه: قد تؤثر الكتابة أو النقر على النافذة النشطة حالياً. تأكد من أن النافذة والمؤشر في المكان الصحيح.

هل توافق على التنفيذ؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            try:
                outcome = self.agent.execute(action)
                self.append_message("النتيجة", outcome)
            except Exception as exc:
                self.append_message("خطأ", f"تعذر تنفيذ الإجراء: {exc}")
        else:
            self.append_message("النظام", "تم إلغاء الإجراء بناءً على اختيارك.")

    def stop_agent(self) -> None:
        self.agent.request_stop()
        if self.worker is not None and self.worker.isRunning():
            self.worker.requestInterruption()
        self.status.setText("تم طلب إيقاف المهمة. قد يستمر طلب الشبكة الحالي حتى انتهاء مهلة الاتصال.")
        self.append_message("النظام", "تم تسجيل طلب الإيقاف. لن تُنفذ أي أداة دون موافقتك.")
