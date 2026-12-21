from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.agent import Agent
from core.config import load_config


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.config = load_config()
        self.agent = Agent(self.config)
        self.setWindowTitle("WISAM AI | وكيل الحاسوب")
        self.resize(980, 680)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        root = QWidget()
        layout = QVBoxLayout(root)

        heading = QLabel("WISAM AI — وكيل الذكاء الاصطناعي للحاسوب")
        heading.setStyleSheet("font-size: 22px; font-weight: 700; padding: 8px;")
        layout.addWidget(heading)

        self.status = QLabel("جاهز. اكتب ما تريد إنجازه.")
        self.status.setStyleSheet("color: #64748b; padding: 4px;")
        layout.addWidget(self.status)

        self.conversation = QTextEdit()
        self.conversation.setReadOnly(True)
        self.conversation.setPlaceholderText("ستظهر المحادثة هنا...")
        layout.addWidget(self.conversation, 1)

        row = QHBoxLayout()
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText("مثال: افتح موقع GitHub")
        self.prompt.returnPressed.connect(self.submit_prompt)
        row.addWidget(self.prompt, 1)

        send = QPushButton("إرسال")
        send.clicked.connect(self.submit_prompt)
        row.addWidget(send)
        layout.addLayout(row)

        stop = QPushButton("إيقاف")
        stop.clicked.connect(self.stop_agent)
        layout.addWidget(stop)

        self.setCentralWidget(root)
        self.append_message("النظام", "مرحباً! أنا WISAM AI. سأعرض عليك أي إجراء قبل تنفيذه.")

    def append_message(self, speaker: str, message: str) -> None:
        self.conversation.append(f"<b>{speaker}:</b> {message}")

    def submit_prompt(self) -> None:
        text = self.prompt.text().strip()
        if not text:
            return
        self.prompt.clear()
        self.append_message("أنت", text)
        try:
            result = self.agent.handle(text)
            self.append_message("WISAM AI", result.message)
            if result.action is not None:
                answer = QMessageBox.question(
                    self,
                    "تأكيد تنفيذ الإجراء",
                    f"{result.action.description}\n\nهل توافق على التنفيذ؟",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer == QMessageBox.StandardButton.Yes:
                    outcome = self.agent.execute(result.action)
                    self.append_message("النتيجة", outcome)
                else:
                    self.append_message("النظام", "تم إلغاء الإجراء بناءً على اختيارك.")
        except Exception as exc:
            self.append_message("خطأ", f"تعذر معالجة الطلب: {exc}")
        self.status.setText("جاهز لاستقبال طلب جديد.")

    def stop_agent(self) -> None:
        self.agent.request_stop()
        self.status.setText("تم طلب إيقاف المهام.")
        self.append_message("النظام", "تم إيقاف/إلغاء المهمة الحالية.")
