"""T31 退避重投 + 回执态 + 出站箱留存。"""
import pytest
from settlement_impact.canonical import EvidenceAnchor
from settlement_impact.config import CollabConfig
from settlement_impact.writeback.client import CollabClient, TodoItem
from settlement_impact.writeback.outbox import Outbox, classify_failure, DELIVERED, MANUAL, FAILED

def item(todo_id="T1"):
    i = TodoItem(todo_id,"2026Q1","心血管内科","差异",
                 (EvidenceAnchor("settlement_row","","f","第6行","x"),))
    i.state="已确认"; i.confirmer="审核员"
    return i

def test_5xx_then_success():
    client = CollabClient(cfg := CollabConfig("http://c","tk"))
    box = Outbox(client, max_attempts=3)
    box.enqueue(item())
    calls = {"n":0}
    def req(u,m,h,b):
        calls["n"]+=1
        return (503,{}) if calls["n"]==1 else (201,{})
    entries = box.flush(requester=req, _sleep=lambda s:None)
    assert entries[0].receipt == DELIVERED
    assert entries[0].attempts == 2

def test_4xx_permanent_failure_no_retry():
    box = Outbox(CollabClient(CollabConfig("http://c","tk")), max_attempts=3)
    box.enqueue(item()); calls={"n":0}
    def req(u,m,h,b):
        calls["n"]+=1; return 400, {}
    entries = box.flush(requester=req, _sleep=lambda s:None)
    assert calls["n"] == 1 and entries[0].receipt == FAILED

def test_retry_exhausted_manual_takeover():
    box = Outbox(CollabClient(CollabConfig("http://c","tk")), max_attempts=2)
    box.enqueue(item())
    entries = box.flush(requester=lambda *a:(500,{}), _sleep=lambda s:None)
    assert entries[0].receipt == MANUAL
    assert any(e["receipt"]==MANUAL for e in box.inspect())

def test_reuse_original_idempotency_key_on_retry():
    box = Outbox(CollabClient(CollabConfig("http://c","tk")), max_attempts=3)
    it = item(); box.enqueue(it)
    key = it.idempotency_key
    def req(u,m,h,b):
        assert h["Idempotency-Key"] == key
        return 201, {}
    box.flush(requester=req, _sleep=lambda s:None)

def test_failure_classification_four_types():
    assert classify_failure(401) == "鉴权失败"
    assert classify_failure(403) == "鉴权失败"
    assert classify_failure(0,"GUARD_BLOCKED") == "载荷被护栏拦截"
    assert classify_failure(500) == "服务端错误"
    assert classify_failure(408,"timeout") == "网络超时"

def test_inspect_advice():
    box = Outbox(CollabClient(CollabConfig("http://c","tk")), max_attempts=3)
    box.enqueue(item())
    box.flush(requester=lambda *a:(401,{}), _sleep=lambda s:None)
    rep = box.inspect()
    assert rep and rep[0]["failure_class"]=="鉴权失败" and rep[0]["advice"]
