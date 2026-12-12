"""T28 / T44 载荷白名单护栏：命中禁列拒发 + 正常载荷通过。"""
from settlement_impact.core.payload_guard import check_payload, GuardDecision

def test_banned_payload_rejected():
    payload = {"todo_id":"T1","title":"清算差异","body":"建议考核扣款100元"}
    d = check_payload(payload)
    assert not d.allowed and d.error_code == "GUARD_BLOCKED"
    assert any("考核扣款" in h for h in d.hit_fields)
    assert "未外发" in d.describe()

def test_non_whitelist_field_rejected():
    d = check_payload({"todo_id":"T1","secret_field":"x"})
    assert not d.allowed and any("非白名单字段" in h for h in d.hit_fields)

def test_clean_payload_passes():
    payload = {"todo_id":"T1","title":"清算差异待核实","body":"请核对第6行","assignee":"医保办","source_ref":"f.xlsx:第6行"}
    assert check_payload(payload).allowed
