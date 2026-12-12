"""协作平台待办幂等回写客户端 + 人工确认门。

契约：POST {collab_base_url}/api/v1/todos，authorization: bearer $COLLAB_TOKEN，
Idempotency-Key: sha256(期间|科室|差异类型|依据锚点)。只有「已确认」状态条目进发送队列，
未确认条目外发次数 0；同幂等键重复确认只产生 1 条待办。
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Callable, Mapping

from ..canonical import EvidenceAnchor
from ..config import CollabConfig
from ..core.payload_guard import GuardDecision, check_payload

Requester = Callable[[str, str, Mapping[str, str], dict], tuple[int, dict]]


def todo_idempotency_key(
    period: str, dept: str, diff_type: str, anchors: tuple[EvidenceAnchor, ...]
) -> str:
    anchor_repr = "|".join(f"{a.kind}:{a.source_ref}:{a.locator}" for a in anchors)
    return hashlib.sha256(f"{period}|{dept}|{diff_type}|{anchor_repr}".encode("utf-8")).hexdigest()


@dataclass
class TodoItem:
    """一条待办：载荷 + 幂等键 + 差异状态 + 确认人。"""

    todo_id: str
    period: str
    dept: str
    diff_type: str
    anchors: tuple[EvidenceAnchor, ...]
    state: str = "待核实"
    confirmer: str = ""
    title: str = ""
    body: str = ""
    assignee: str = ""
    due_date: str = ""
    source_ref: str = ""

    @property
    def idempotency_key(self) -> str:
        return todo_idempotency_key(self.period, self.dept, self.diff_type, self.anchors)

    @property
    def confirmed(self) -> bool:
        return self.state == "已确认" and bool(self.confirmer)

    def payload(self) -> dict:
        return {
            "todo_id": self.todo_id, "title": self.title or f"{self.dept}清算差异待核实",
            "body": self.body, "assignee": self.assignee, "due_date": self.due_date,
            "source_ref": self.source_ref,
            "basis_summary": "｜".join(f"{a.label}({a.locator})" for a in self.anchors),
        }


@dataclass
class WritebackResult:
    sent: list[str] = field(default_factory=list)
    skipped_unconfirmed: list[str] = field(default_factory=list)
    guard_blocked: list[GuardDecision] = field(default_factory=list)
    duplicate: list[str] = field(default_factory=list)
    seen_keys: set[str] = field(default_factory=set)

    @property
    def external_calls(self) -> int:
        return len(self.sent) + len(self.duplicate)  # 重复键仍发一次（服务端幂等）


class CollabClient:
    """协作平台待办写入客户端。"""

    def __init__(self, config: CollabConfig | None = None, requester: Requester | None = None):
        self.config = config or CollabConfig.from_env()
        self.requester = requester

    def _url(self) -> str:
        return f"{self.config.base_url}/api/v1/todos"

    def _headers(self, key: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.config.token}",
            "Content-Type": "application/json",
            "Idempotency-Key": key,
        }

    def send(self, item: TodoItem, result: WritebackResult) -> int:
        """发送一条待办。返回 HTTP 状态码；未确认 / 护栏拦截 / 重复键不发新待办。"""
        if not item.confirmed:
            result.skipped_unconfirmed.append(item.todo_id)
            return 0
        decision = check_payload(item.payload())
        if not decision.allowed:
            result.guard_blocked.append(decision)
            return 0
        key = item.idempotency_key
        if key in result.seen_keys:
            result.duplicate.append(item.todo_id)
            return 201  # 服务端幂等，不产生新待办
        result.seen_keys.add(key)

        if self.requester is None:
            import httpx

            resp = httpx.post(self._url(), headers=self._headers(key), json=item.payload(), timeout=30.0)
            status = resp.status_code
        else:
            status, _ = self.requester(self._url(), "POST", self._headers(key), item.payload())
        if status < 400:
            result.sent.append(item.todo_id)
        return status

    def send_batch(self, items: list[TodoItem]) -> WritebackResult:
        result = WritebackResult()
        for item in items:
            self.send(item, result)
        return result
