"""T22 幂等键与批次指纹去重。"""
from pathlib import Path
from settlement_impact.adapters.fingerprint import FingerprintRegistry, fingerprint
from settlement_impact.canonical import EvidenceAnchor
from settlement_impact.core.idempotency import (
    BatchLedger, IdempotencyLedger, idempotency_key,
)

def anchor(locator):
    return EvidenceAnchor("settlement_row","结算清单原始行","f.xlsx",locator,"x")

def test_same_key_same_idempotency_key():
    a = (anchor("第6行"),)
    k1 = idempotency_key("2026Q1","心血管内科","费用勾稽差异", a)
    k2 = idempotency_key("2026Q1","心血管内科","费用勾稽差异", a)
    assert k1 == k2 and len(k1) == 64

def test_different_anchors_different_key():
    k1 = idempotency_key("2026Q1","心血管内科","差异",(anchor("第6行"),))
    k2 = idempotency_key("2026Q1","心血管内科","差异",(anchor("第7行"),))
    assert k1 != k2

def test_ledger_no_duplicate():
    ledger = IdempotencyLedger()
    assert ledger.register("k","d1") is True
    assert ledger.register("k","d2") is False
    assert ledger.is_duplicate("k") and len(ledger)==1

def test_batch_replay_zero_duplicate(tmp_path):
    f = tmp_path/"b.csv"; f.write_text("a,b\n1,2\n",encoding="utf-8")
    fp = fingerprint(f)
    ledger = BatchLedger()
    assert ledger.register(fp, ("k1","k2")) is True
    assert ledger.register(fp, ("k1","k2")) is False
    assert ledger.reuse(fp) == ("k1","k2")

def test_fingerprint_change_reproduces(tmp_path):
    f = tmp_path/"b.csv"; f.write_text("a,b\n1,2\n",encoding="utf-8")
    fp1 = fingerprint(f)
    f.write_text("a,b\n1,2\n3,4\n",encoding="utf-8")
    fp2 = fingerprint(f)
    assert fp1.key() != fp2.key()
