from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QLabel, QVBoxLayout
)

from core.config import AppConfig


class SettingsDialog(QDialog):
    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("إعدادات الذكاء الاصطناعي")
        self.setMinimumWidth(520)
        self.setLayoutDirection(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.LayoutDirection.RightToLeft)
        layout = QVBoxLayout(self)
        note = QLabel("أدخل بيانات مزود متوافق مع OpenAI. تُحفظ المفاتيح في مخزن بيانات الاعتماد الخاص بنظام التشغيل، ولا تُرفع إلى GitHub.")
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QFormLayout()
        self.base_url = QLineEdit(config.base_url)
        self.base_url.setPlaceholderText("https://api.openai.com/v1")
        self.model = QLineEdit(config.model)
        self.model.setPlaceholderText("اسم النموذج")
        self.api_key = QLineEdit(config.api_key)
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText("مفتاح API")
        form.addRow("عنوان API:", self.base_url)
        form.addRow("النموذج:", self.model)
        form.addRow("مفتاح API:", self.api_key)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> tuple[str, str, str]:
        return self.base_url.text().strip(), self.model.text().strip(), self.api_key.text().strip()
