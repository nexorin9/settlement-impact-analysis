"""发言缓冲：每累计 5 条触发一次裁决（源 LogMonitor 阈值语义）。"""
from __future__ import annotations

from dataclasses import dataclass, field

HOST_SPEECH_THRESHOLD = 5  # 源 monitor.py::host_speech_threshold


@dataclass
class Speech:
    analyst: str
    item_id: str
    text: str
    anchor: str = ""


@dataclass
class BufferResult:
    speeches: list[Speech]
    trigger_points: list[int] = field(default_factory=list)

    @property
    def triggered(self) -> bool:
        return bool(self.trigger_points)


class SpeechBuffer:
    """按条目累计发言，达到阈值触发一次裁决。"""

    def __init__(self, threshold: int = HOST_SPEECH_THRESHOLD):
        self.threshold = threshold
        self._pending: dict[str, list[Speech]] = {}
        self.trigger_points: dict[str, int] = {}

    def add(self, speech: Speech) -> bool:
        """加入一条发言；返回是否触发裁决。"""
        bucket = self._pending.setdefault(speech.item_id, [])
        bucket.append(speech)
        if len(bucket) >= self.threshold and speech.item_id not in self.trigger_points:
            self.trigger_points[speech.item_id] = len(bucket)
            return True
        return False

    def pending(self, item_id: str) -> list[Speech]:
        return list(self._pending.get(item_id, []))
