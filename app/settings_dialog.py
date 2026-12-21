from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QLabel, QVBoxLayout
)

from core.config import AppConfig


class SettingsDialog(QDialog):
    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("إعدادات الذكاء الاصطناعي")
        self.setMinimumWidth(540)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        layout = QVBoxLayout(self)
        note = QLabel(
            "يدعم البرنامج Google Gemini API وواجهات OpenAI المتوافقة. "
            "تُحفظ المفاتيح في مخزن بيانات اعتماد Windows ولا تُرفع إلى GitHub."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QFormLayout()
        self.base_url = QLineEdit(config.base_url)
        self.base_url.setPlaceholderText("https://generativelanguage.googleapis.com/v1beta")
        self.model = QLineEdit(config.model)
        self.model.setPlaceholderText("gemini-3.5-flash-lite")
        self.api_key = QLineEdit(config.api_key)
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText("مفتاح Gemini API أو OpenAI API")
        form.addRow("عنوان API:", self.base_url)
        form.addRow("النموذج:", self.model)
        form.addRow("مفتاح API:", self.api_key)
        layout.addLayout(form)
        hint = QLabel(
            "إعداد Gemini المقترح: العنوان https://generativelanguage.googleapis.com/v1beta "
            "واسم النموذج gemini-3.5-flash-lite. يمكنك تغييره إلى نموذج متاح لحسابك. تختلف الإتاحة والحصص المجانية حسب الحساب والمنطقة."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> tuple[str, str, str]:
        return self.base_url.text().strip(), self.model.text().strip(), self.api_key.text().strip()
