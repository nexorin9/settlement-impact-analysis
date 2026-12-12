"""出站箱：指数退避重投 + 回执态 + 人工接管标记。

5xx 指数退避重试有上限，4xx 不重试并记错误码；条目留在 outbox 直到收到回执。
回执态（已送达 / 失败 / 待重投）与差异状态同事务推进。失败一律不静默改数据。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Mapping

from .client import CollabClient, Requester, TodoItem

DELIVERED = "已送达"
FAILED = "失败"
RETRY = "待重投"
MANUAL = "需人工接管"

FAILURE_CLASSES = ("鉴权失败", "载荷被护栏拦截", "服务端错误", "网络超时")


def classify_failure(status: int, error: str = "") -> str:
    """失败归因四类：鉴权失败 / 载荷被护栏拦截 / 服务端错误 / 网络超时。"""
    if status in (401, 403) or "auth" in error.lower() or "token" in error.lower():
        return "鉴权失败"
    if "GUARD_BLOCKED" in error or "护栏" in error:
        return "载荷被护栏拦截"
    if status >= 500:
        return "服务端错误"
    if "timeout" in error.lower() or status == 408:
        return "网络超时"
    return "服务端错误"


FAILURE_ADVICE = {
    "鉴权失败": "核对 $COLLAB_TOKEN 是否有效、是否过期，更新后重投",
    "载荷被护栏拦截": "检查载荷是否含考核扣款/绩效挂钩/处罚建议字段，移除后由人工确认重投",
    "服务端错误": "协作平台服务端故障，等待恢复后走退避重投",
    "网络超时": "院内网络抖动，稍后重投；沿用原幂等键不会产生重复待办",
}


@dataclass
class OutboxEntry:
    item: TodoItem
    receipt: str = RETRY
    attempts: int = 0
    last_failure: str = ""
    failure_class: str = ""
    last_attempt_at: str = ""

    def needs_manual(self, max_attempts: int) -> bool:
        return self.receipt == MANUAL or self.attempts >= max_attempts


@dataclass
class Outbox:
    """出站箱：按幂等键索引，重投沿用原键。"""

    client: CollabClient
    entries: dict[str, OutboxEntry] = field(default_factory=dict)
    max_attempts: int = 3

    def enqueue(self, item: TodoItem) -> None:
        key = item.idempotency_key
        self.entries.setdefault(key, OutboxEntry(item=item))

    def flush(
        self,
        requester: Requester | None = None,
        _sleep: Callable[[float], None] = lambda s: None,
    ) -> list[OutboxEntry]:
        """遍历出站箱重投；5xx 指数退避，4xx 停，成功记已送达。"""
        for key, entry in self.entries.items():
            if entry.receipt == DELIVERED:
                continue
            if entry.needs_manual(self.max_attempts):
                entry.receipt = MANUAL
                continue
            client = CollabClient(self.client.config, requester or self.client.requester)
            from datetime import datetime, timezone
            entry.last_attempt_at = datetime.now(timezone.utc).isoformat()
            calls = {"n": 0}
            def req(url, method, headers, body):
                calls["n"] += 1
                return (client.requester or _default_requester)(url, method, headers, body)

            status = 0
            error = ""
            for attempt in range(self.max_attempts - entry.attempts):
                try:
                    status, _ = req(client._url(), "POST", client._headers(key), entry.item.payload())
                except (TimeoutError, ConnectionError) as exc:
                    error = str(exc)
                    status = 408
                if status < 400:
                    entry.receipt = DELIVERED
                    entry.attempts += 1
                    break
                if 400 <= status < 500:
                    entry.receipt = FAILED
                    entry.failure_class = classify_failure(status, error)
                    entry.last_failure = f"status={status} {error}"
                    entry.attempts += 1
                    break
                # 5xx 退避
                entry.attempts += 1
                entry.failure_class = "服务端错误"
                entry.last_failure = f"status={status}"
                if entry.attempts >= self.max_attempts:
                    entry.receipt = MANUAL
                    break
                _sleep(min(2 ** (entry.attempts - 1), 8))
        return list(self.entries.values())

    def retry_one(self, key: str, requester: Requester | None = None) -> OutboxEntry | None:
        """人工重投：沿用原幂等键。"""
        if key not in self.entries:
            return None
        entry = self.entries[key]
        entry.receipt = RETRY
        entry.attempts = max(0, entry.attempts - 1)  # 人工重投给一次新机会
        saved = self.max_attempts
        self.max_attempts = min(self.max_attempts, entry.attempts + 1)
        self.flush(requester=requester)
        self.max_attempts = saved
        return entry

    def inspect(self) -> list[dict]:
        """巡检视图：未送达 / 待重投 / 失败条目，附失败原因与最后尝试时间。"""
        return [
            {
                "todo_id": e.item.todo_id,
                "idempotency_key": key,
                "receipt": e.receipt,
                "attempts": e.attempts,
                "failure_class": e.failure_class,
                "advice": FAILURE_ADVICE.get(e.failure_class, ""),
                "last_attempt_at": e.last_attempt_at,
                "last_failure": e.last_failure,
            }
            for key, e in self.entries.items() if e.receipt != DELIVERED
        ]


def _default_requester(url, method, headers, body):
    import httpx
    resp = httpx.post(url, headers=dict(headers), json=body, timeout=30.0)
    return resp.status_code, resp.json()
