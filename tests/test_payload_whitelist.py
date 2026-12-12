"""T28 白名单正常路径：只含白名单字段的载荷通过护栏并完成发送。"""
from __future__ import annotations

from settlement_impact.canonical import EvidenceAnchor
from settlement_impact.config import CollabConfig
from settlement_impact.core.payload_guard import ALLOWED_FIELDS, check_payload
from settlement_impact.writeback.client import CollabClient, TodoItem


def _item(body: str = "本期勾稽差额待复核") -> TodoItem:
    anchor = EvidenceAnchor("settlement_row", "结算清单原始行", "f.xlsx", "第6行", "心梗 1000 元")
    item = TodoItem("T-OK", "2026Q1", "心血管内科", "费用勾稽差异", (anchor,),
                    state="已确认", confirmer="医保办专员")
    item.body = body
    item.assignee = "心血管内科"
    item.due_date = "2026-03-01"
    return item


def test_whitelist_payload_passes_guard():
    decision = check_payload(_item().payload())
    assert decision.allowed, decision.describe()
    assert set(_item().payload()).issubset(set(ALLOWED_FIELDS))


def test_whitelist_payload_sends_without_block():
    calls = []

    def req(url, method, headers, body):
        calls.append((url, method, dict(headers), dict(body)))
        return 201, {}

    result = CollabClient(CollabConfig(base_url="http://collab.local", token="tk"), req).send_batch([_item()])
    assert result.sent == ["T-OK"]
    assert result.guard_blocked == []
    assert len(calls) == 1
    assert calls[0][1] == "POST"
    assert calls[0][0].endswith("/api/v1/todos")


def test_banned_word_in_body_blocked_with_zero_external_calls():
    calls = []

    def req(url, method, headers, body):
        calls.append(1)
        return 201, {}

    result = CollabClient(CollabConfig(base_url="http://collab.local", token="tk"), req).send_batch(
        [_item(body="建议考核扣款 120 元")]
    )
    assert result.sent == []
    assert result.guard_blocked and result.guard_blocked[0].error_code == "GUARD_BLOCKED"
    assert calls == [], "护栏拦截后不得发生任何外发调用"
