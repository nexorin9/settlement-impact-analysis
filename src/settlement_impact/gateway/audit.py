"""调用审计元数据：model / base_url / 请求 id / 耗时 / token / 重试 / 降级档。"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .client import InvokeResult


@dataclass(frozen=True)
class CallAudit:
    model: str
    base_url: str
    request_id: str
    latency_ms: int
    tokens: int
    retries: int
    degrade_tier: str = ""

    @classmethod
    def from_result(cls, result: InvokeResult) -> "CallAudit":
        return cls(**result.audit_meta())

    def to_dict(self) -> dict:
        return asdict(self)
