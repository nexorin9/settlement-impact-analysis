"""目录监听：watch/settlement-inbox/<期间>/ 批次到达即处理 + 文件指纹幂等。

重复投递同一文件（或监听重复触发）只处理一次。用 QFileSystemWatcher，
但去重逻辑与 Qt 事件解耦，便于离屏测试直接调用 scan_once。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QFileSystemWatcher, QObject, Signal

from ..adapters.fingerprint import FingerprintRegistry, fingerprint

SUPPORTED_SUFFIXES = (".xlsx", ".xlsm", ".csv")


class InboxWatcher(QObject):
    """投递目录监听器。"""

    batch_arrived = Signal(str)  # 新批次文件路径

    def __init__(self, inbox_dir: str | Path, registry: FingerprintRegistry | None = None):
        super().__init__()
        self.inbox_dir = Path(inbox_dir)
        self.registry = registry or FingerprintRegistry()
        self._watcher = QFileSystemWatcher()
        self._processed: set[str] = set()

    def start(self) -> None:
        """开始监听：目录不存在时先创建，再加路径。"""
        self.inbox_dir.mkdir(parents=True, exist_ok=True)
        existing = self._watcher.addPath(str(self.inbox_dir))
        if not existing and str(self.inbox_dir) not in self._watcher.directories():
            self._watcher.addPath(str(self.inbox_dir))
        self._watcher.directoryChanged.connect(lambda _: self.scan_once())

    def candidate_files(self) -> list[Path]:
        """按期间子目录收集所有候选文件（只看支持的后缀）。"""
        files: list[Path] = []
        if not self.inbox_dir.exists():
            return files
        for p in sorted(self.inbox_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES:
                files.append(p)
        return files

    def scan_once(self, on_new: Callable[[str], None] | None = None) -> list[str]:
        """扫描一次：指纹去重，新批次触发 batch_arrived，返回新批次路径。"""
        new_files: list[str] = []
        for p in self.candidate_files():
            fp = fingerprint(p)
            if self.registry.is_duplicate(fp):
                continue
            self.registry.register(fp)
            self._processed.add(str(p))
            new_files.append(str(p))
            self.batch_arrived.emit(str(p))
            if on_new:
                on_new(str(p))
        return new_files

    def processed_count(self) -> int:
        return len(self._processed)
