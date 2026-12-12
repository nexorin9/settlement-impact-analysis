"""T14 写回客户端：人工确认门 + 幂等键头 + 同键一条待办。"""
import pytest
from settlement_impact.canonical import EvidenceAnchor
from settlement_impact.config import CollabConfig
from settlement_impact.writeback.client import CollabClient, TodoItem, WritebackResult, todo_idempotency_key

def anchor():
    return EvidenceAnchor("settlement_row","结算清单原始行","f.xlsx","第6行","x")

def item(state="待核实", confirmer="", todo_id="T1"):
    i = TodoItem(todo_id, "2026Q1","心血管内科","费用勾稽差异",(anchor(),))
    i.state = state; i.confirmer = confirmer
    return i

def cfg(): return CollabConfig(base_url="http://collab.local", token="tk")

def test_unconfirmed_zero_external_calls():
    calls = {"n":0}
    def req(u,m,h,b):
        calls["n"]+=1; return 201, {}
    result = CollabClient(cfg(), req).send_batch([item("待核实","")])
    assert calls["n"] == 0
    assert result.skipped_unconfirmed == ["T1"]

def test_confirmed_sends_with_idempotency_header():
    seen = {}
    def req(u,m,h,b):
        seen.update(h); return 201, {}
    result = CollabClient(cfg(), req).send_batch([item("已确认","医保办专员")])
    assert result.sent == ["T1"]
    assert "Idempotency-Key" in seen and len(seen["Idempotency-Key"]) == 64
    assert seen["Authorization"].startswith("Bearer ")

def test_same_key_only_one_todo():
    calls = {"n":0}
    def req(u,m,h,b):
        calls["n"]+=1; return 201, {}
    result = CollabClient(cfg(), req).send_batch([item("已确认","x","T1"), item("已确认","x","T1")])
    assert result.sent == ["T1"] and result.duplicate == ["T1"]
    assert calls["n"] == 1  # 服务端只收到一次

def test_4xx_no_sent_recorded():
    def req(u,m,h,b): return 400, {"error":"bad"}
    result = CollabClient(cfg(), req).send_batch([item("已确认","x")])
    assert result.sent == []

def test_key_changes_with_anchor():
    k1 = todo_idempotency_key("2026Q1","心血管内科","差异",(anchor(),))
    k2 = todo_idempotency_key("2026Q1","心血管内科","差异",(EvidenceAnchor("settlement_row","","f","第7行","x"),))
    assert k1 != k2
