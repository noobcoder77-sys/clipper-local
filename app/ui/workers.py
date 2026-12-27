import traceback
from PySide6.QtCore import QThread, Signal
from app.core.process import CancelToken, OperationCancelled


class Worker(QThread):
    progress = Signal(int, str)
    succeeded = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, action, parent=None):
        super().__init__(parent)
        self.action = action
        self.token = CancelToken()

    def run(self):
        try:
            result = self.action(self.token, self.progress.emit)
            self.token.check()
            self.succeeded.emit(result)
        except OperationCancelled:
            self.cancelled.emit()
        except Exception as exc:
            traceback.print_exc()
            self.failed.emit(str(exc))
