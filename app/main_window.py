from PySide6.QtCore import QBuffer, QIODevice, QThread, Signal, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPushButton, QTextEdit, QVBoxLayout, QWidget,
)

import pyautogui

from app.settings_dialog import SettingsDialog
from core.agent import Agent
from core.config import load_config, save_config
from core.llm import ask_model
from core.safety import is_safe_sequence_newline


class AIWorker(QThread):
    completed = Signal(str, object)
    failed = Signal(str)

    def __init__(self, config, prompt: str, screenshot_bytes: bytes | None = None, screenshot_size=None, screen_size=None) -> None:
        super().__init__()
        self.config = config
        self.prompt_text = prompt
        self.screenshot_bytes = screenshot_bytes
        self.screenshot_size = screenshot_size
        self.screen_size = screen_size

    def run(self) -> None:
        try:
            message, action = ask_model(
                self.config, self.prompt_text, screenshot_bytes=self.screenshot_bytes,
                screenshot_size=self.screenshot_size, screen_size=self.screen_size
            )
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
        self.resize(1000, 700)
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
        self.prompt.setPlaceholderText("مثال: افتح موقع GitHub أو اشرح ما يظهر على الشاشة...")
        self.prompt.returnPressed.connect(self.submit_prompt)
        row.addWidget(self.prompt, 1)

        self.voice_button = QPushButton("🎙 إملاء صوتي")
        self.voice_button.setToolTip("يفتح الإملاء الصوتي المدمج في Windows باستخدام Win + H.")
        self.voice_button.clicked.connect(self.start_windows_dictation)
        row.addWidget(self.voice_button)

        self.screen_button = QPushButton("تحليل الشاشة")
        self.screen_button.setToolTip("التقاط صورة للشاشة ومراجعتها قبل إرسالها إلى مزود الذكاء الاصطناعي.")
        self.screen_button.clicked.connect(self.capture_screen_for_analysis)
        row.addWidget(self.screen_button)

        self.send_button = QPushButton("إرسال")
        self.send_button.clicked.connect(self.submit_prompt)
        row.addWidget(self.send_button)
        layout.addLayout(row)

        stop = QPushButton("إيقاف")
        stop.clicked.connect(self.stop_agent)
        layout.addWidget(stop)

        self.setCentralWidget(root)
        self.append_message(
            "النظام",
            "مرحباً! أنا WISAM AI. يمكنك طلب تحليل الشاشة، ولن تُرسل صورتها إلا بعد موافقتك.",
        )

    def append_message(self, speaker: str, message: str) -> None:
        safe = message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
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
                self.append_message(
                    "النظام",
                    "تم حفظ الإعدادات محلياً. مفتاح API محفوظ في مخزن بيانات اعتماد النظام.",
                )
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

    def _capture_screen_bytes(self) -> tuple[QPixmap, bytes, tuple[int, int], tuple[int, int]]:
        screen = QApplication.primaryScreen()
        if screen is None:
            raise RuntimeError("لم يتم العثور على شاشة لالتقاط صورتها.")
        pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            raise RuntimeError("تعذر التقاط صورة الشاشة.")
        preview = pixmap.scaled(
            1600, 1000,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        buffer = QBuffer()
        if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
            raise RuntimeError("تعذر تجهيز صورة الشاشة.")
        try:
            if not preview.save(buffer, "PNG"):
                raise RuntimeError("تعذر تحويل صورة الشاشة.")
            image_bytes = bytes(buffer.data())
        finally:
            buffer.close()
        screen_width, screen_height = pyautogui.size()
        return preview, image_bytes, (preview.width(), preview.height()), (screen_width, screen_height)

    def capture_screen_for_analysis(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        if not self.config.base_url.strip() or not self.config.model.strip() or not self.config.api_key.strip():
            QMessageBox.information(
                self, "إعداد الذكاء الاصطناعي",
                "أدخل عنوان API واسم النموذج ومفتاح API أولاً من الإعدادات.",
            )
            return
        try:
            preview, image_bytes, screenshot_size, screen_size = self._capture_screen_bytes()
        except Exception as exc:
            QMessageBox.critical(self, "تعذر التقاط الشاشة", str(exc))
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("مراجعة صورة الشاشة قبل الإرسال")
        dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        dialog.resize(900, 650)
        dialog_layout = QVBoxLayout(dialog)
        notice = QLabel(
            "راجع الصورة أدناه. إذا وافقت، ستُرسل صورة الشاشة إلى مزود API المحدد في الإعدادات لتحليلها. "
            "قد تحتوي الصورة على معلومات شخصية أو سرية."
        )
        notice.setWordWrap(True)
        dialog_layout.addWidget(notice)

        image_label = QLabel()
        image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        image_label.setPixmap(
            preview.scaled(
                860, 500,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        dialog_layout.addWidget(image_label, 1)

        buttons = QDialogButtonBox()
        send_button = buttons.addButton("أوافق، أرسل الصورة للتحليل", QDialogButtonBox.ButtonRole.AcceptRole)
        cancel_button = buttons.addButton("إلغاء", QDialogButtonBox.ButtonRole.RejectRole)
        send_button.clicked.connect(dialog.accept)
        cancel_button.clicked.connect(dialog.reject)
        dialog_layout.addWidget(buttons)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            user_screen_request = self.prompt.text().strip()
            self.prompt.clear()
            if user_screen_request:
                self.append_message("أنت", user_screen_request)
            else:
                user_screen_request = "حلل صورة الشاشة الحالية واشرح ما يظهر فيها باللغة العربية."
            self.append_message("النظام", "وافقت على إرسال صورة الشاشة إلى مزود الذكاء الاصطناعي.")
            self.start_ai_request(
                user_screen_request + " نفّذ تلقائياً الخطوات الآمنة المطلوبة صراحةً، وتوقف عند أي إجراء حساس أو غير واضح.",
                screenshot_bytes=image_bytes, screenshot_size=screenshot_size, screen_size=screen_size,
            )
        else:
            self.append_message("النظام", "تم إلغاء إرسال صورة الشاشة. لم تُرسل الصورة.")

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
            self.start_ai_request(text)
        else:
            self.append_message("WISAM AI", result.message)

    def start_ai_request(
        self, prompt: str, screenshot_bytes: bytes | None = None,
        screenshot_size: tuple[int, int] | None = None,
        screen_size: tuple[int, int] | None = None,
    ) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        self.status.setText("يفكر WISAM AI...")
        self.send_button.setEnabled(False)
        self.screen_button.setEnabled(False)
        self.voice_button.setEnabled(False)
        self.worker = AIWorker(self.config, prompt, screenshot_bytes, screenshot_size, screen_size)
        self.worker.completed.connect(self.on_ai_completed)
        self.worker.failed.connect(self.on_ai_failed)
        self.worker.finished.connect(self.on_worker_finished)
        self.worker.start()

    def on_ai_completed(self, message: str, action: object) -> None:
        self.append_message("WISAM AI", message)
        if action is not None:
            self.confirm_action(action)

    def on_ai_failed(self, error: str) -> None:
        self.append_message("خطأ", f"تعذر الاتصال بنموذج الذكاء الاصطناعي: {error}")
        self.append_message(
            "النظام",
            "قد لا يدعم النموذج تحليل الصور. تحقق من دعم الرؤية في مزود API واسم النموذج.",
        )

    def on_worker_finished(self) -> None:
        self.send_button.setEnabled(True)
        self.screen_button.setEnabled(True)
        self.voice_button.setEnabled(True)
        self.status.setText("جاهز لاستقبال طلب جديد.")
        self.worker = None

    def confirm_action(self, action) -> None:
        if isinstance(action, list):
            self._run_action_sequence(action, 0)
            return
        if self._is_autonomous_safe(action):
            self._run_action_sequence([action], 0)
            return
        action_details = action.description
        if action.kind == "mouse_click":
            action_details += f"\nموقع النقرة على الشاشة: ({action.payload['x']}, {action.payload['y']})"
        warning = (
            f"{action_details}\n\n"
            "تنبيه: قد تؤثر الكتابة أو النقر على النافذة النشطة حالياً. "
            "تأكد من أن النافذة والمؤشر في المكان الصحيح.\n\n"
            "هل توافق على التنفيذ؟"
        )
        answer = QMessageBox.question(
            self,
            "تأكيد تنفيذ الإجراء",
            warning,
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

    @staticmethod
    def _is_autonomous_safe(action) -> bool:
        # Only bounded, allowlisted tasks run without a prompt.
        return action.kind in {
            "open_app", "type_text", "search_files", "open_url",
            "open_file", "create_text_file",
        }

    def _run_action_sequence(self, actions, index: int) -> None:
        if index >= len(actions):
            self.append_message("النظام", "اكتملت جميع خطوات المهمة تلقائياً.")
            return
        action = actions[index]
        self.append_message("النظام", f"تنفيذ الخطوة {index + 1} من {len(actions)}: {action.description}")
        if not self._is_autonomous_safe(action) and not is_safe_sequence_newline(actions, index):
            self.append_message("النظام", "توقفت المهمة عند خطوة تحتاج إلى تأكيد مستقل حفاظاً على سلامة الجهاز.")
            self._confirm_single_sensitive_action(action)
            return
        try:
            outcome = self.agent.execute(action)
            self.append_message("النتيجة", outcome)
        except Exception as exc:
            self.append_message("خطأ", f"فشلت الخطوة: {exc}. تم إيقاف بقية المهمة.")
            return
        delay_ms = 2200 if action.kind == "open_app" else 500
        QTimer.singleShot(delay_ms, lambda: self._run_action_sequence(actions, index + 1))

    def _confirm_single_sensitive_action(self, action) -> None:
        details = action.description
        if action.kind == "mouse_click":
            details += f"\\nإحداثيات النقرة: ({action.payload['x']}, {action.payload['y']})"
        answer = QMessageBox.question(
            self, "تأكيد إجراء حساس",
            f"{details}\\n\\nهذا الإجراء يحتاج موافقتك. هل تريد المتابعة؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            try:
                self.append_message("النتيجة", self.agent.execute(action))
            except Exception as exc:
                self.append_message("خطأ", f"تعذر تنفيذ الإجراء: {exc}")
        else:
            self.append_message("النظام", "تم إلغاء الإجراء الحساس.")

    def stop_agent(self) -> None:
        self.agent.request_stop()
        if self.worker is not None and self.worker.isRunning():
            self.worker.requestInterruption()
        self.status.setText(
            "تم طلب إيقاف المهمة. قد يستمر طلب الشبكة الحالي حتى انتهاء مهلة الاتصال."
        )
        self.append_message("النظام", "تم تسجيل طلب الإيقاف. لن تُنفذ خطوات إضافية.")
