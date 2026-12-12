"""T41 出站箱巡检与人工重投 + 失败归因。"""
from settlement_impact.canonical import EvidenceAnchor
from settlement_impact.config import CollabConfig
from settlement_impact.writeback.client import CollabClient, TodoItem
from settlement_impact.writeback.outbox import Outbox


def item(todo_id="T1"):
    i = TodoItem(todo_id, "2026Q1", "心血管内科", "差异",
                 (EvidenceAnchor("settlement_row", "", "f", "第6行", "x"),))
    i.state = "已确认"
    i.confirmer = "审核员"
    return i


def test_inspect_count_matches_outbox():
    box = Outbox(CollabClient(CollabConfig("http://c", "tk")), max_attempts=3)
    box.enqueue(item("T1"))
    other = item("T2")
    other.anchors = (EvidenceAnchor("settlement_row", "", "f", "第7行", "x"),)  # 不同锚点 → 不同幂等键
    box.enqueue(other)
    assert len(box.entries) == 2
    assert len(box.inspect()) == 2


def test_inspect_excludes_delivered():
    box = Outbox(CollabClient(CollabConfig("http://c", "tk")), max_attempts=3)
    box.enqueue(item())
    box.flush(requester=lambda *a: (201, {}), _sleep=lambda s: None)
    assert box.inspect() == []


def test_manual_retry_reuses_key_no_duplicate():
    box = Outbox(CollabClient(CollabConfig("http://c", "tk")), max_attempts=3)
    it = item()
    box.enqueue(it)
    key = it.idempotency_key
    box.flush(requester=lambda *a: (500, {}), _sleep=lambda s: None)
    sent_keys = []

    def req(url, method, headers, body):
        sent_keys.append(headers["Idempotency-Key"])
        return 201, {}

    entry = box.retry_one(key, requester=req)
    assert entry.receipt == "已送达"
    assert sent_keys == [key]  # 沿用原键，无重复待办
    assert box.inspect() == []


def test_retry_missing_key_returns_none():
    box = Outbox(CollabClient(CollabConfig("http://c", "tk")))
    assert box.retry_one("not-exist") is None


def test_inspect_has_failure_reason_and_time():
    box = Outbox(CollabClient(CollabConfig("http://c", "tk")), max_attempts=3)
    box.enqueue(item())
    box.flush(requester=lambda *a: (401, {}), _sleep=lambda s: None)
    rep = box.inspect()[0]
    assert rep["failure_class"] == "鉴权失败"
    assert rep["advice"] and rep["last_attempt_at"]
