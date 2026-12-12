"""T9 审计链与 SQLite：状态与审计同事务 + 三锚点回溯 + 跨期读取。"""
import pytest
from settlement_impact.canonical import EvidenceAnchor
from settlement_impact.core.audit import AuditRecord, basis_refs_of
from settlement_impact.store.dao import Store

def anchors():
    return [
        EvidenceAnchor("settlement_row","结算清单原始行","feedback.xlsx","第6行","x"),
        EvidenceAnchor("cost_row","院内成本表对应行","cost.csv","第22-31行","y"),
        EvidenceAnchor("policy_clause","制度条款原文","医保办发〔2021〕34号","§1","z"),
    ]

def test_audit_record_has_who_when_basis_model():
    r = AuditRecord.create("医保办专员","待核实","已确认",anchors(),{"model":"qwen","retries":1})
    assert r.who and r.when_at and len(r.basis_refs)==3 and r.model_meta["model"]=="qwen"

def test_put_difference_and_audit_chain():
    store = Store()
    bid,_ = store.register_batch("fp-1","2026Q1","按季")
    did,new = store.put_difference(bid,"L1","心血管内科","key-1",anchors(),operator="system",state="待核实")
    assert new
    chain = store.audit_chain(did)
    assert {a["kind"] for a in chain["anchors"]} == {"settlement_row","cost_row","policy_clause"}
    assert chain["audit"][0]["who"] == "system"

def test_transaction_rollback_on_injected_failure():
    store = Store()
    bid,_ = store.register_batch("fp-2","2026Q1","按季")
    with pytest.raises(RuntimeError):
        store.put_difference(bid,"L2","骨科","key-2",anchors(),fail_after_difference=True)
    assert store.count_differences(bid)==0

def test_fingerprint_dedup_zero_duplicate():
    store = Store()
    bid1,new1 = store.register_batch("fp-3","2026Q1","按季")
    bid2,new2 = store.register_batch("fp-3","2026Q1","按季")
    assert bid1==bid2 and new1 is True and new2 is False
    store.put_difference(bid1,"L1","心血管内科","k",anchors())
    did,dup = store.put_difference(bid1,"L1","心血管内科","k",anchors())
    assert dup is False and store.count_differences(bid1)==1

def test_state_transition_audit_same_transaction():
    store = Store()
    bid,_ = store.register_batch("fp-4","2026Q1","按季")
    did,_ = store.put_difference(bid,"L1","心血管内科","k",anchors(),state="待核实")
    with pytest.raises(RuntimeError):
        store.transition(did,"待核实","已确认","医保办专员",fail=True)
    assert store.audit_chain(did)["difference"]["state"]=="待核实"
    store.transition(did,"待核实","已确认","医保办专员")
    assert store.audit_chain(did)["difference"]["state"]=="已确认"

def test_cross_period_history():
    store = Store()
    bid,_ = store.register_batch("fp-5","2026Q1","按季")
    store.put_difference(bid,"L1","心血管内科","k",anchors(),state="待核实")
    hist = store.history_by_period("2026Q1")
    assert len(hist)==1 and hist[0]["state"]=="待核实"

def test_basis_refs_of():
    refs = basis_refs_of(anchors())
    assert len(refs)==3 and all(":" in r for r in refs)
