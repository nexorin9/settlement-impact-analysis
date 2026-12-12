"""T7 厂商接口：回执错误码 / 超时 / 部分成功 / 幂等重投 / HL7 解析。"""
from __future__ import annotations

import pytest

from settlement_impact.adapters.api_vendor import fetch_increments, parse_hl7_oru

ITEM = {
    "清单流水号": "LIST-API-0001", "结算期间": "2026Q1", "科别": "心血管内科",
    "主要诊断名称": "急性心肌梗死", "主要诊断代码": "I21.9", "病组码": "CV13",
    "金额合计": "1000.00", "费用分项": {"床位费": "100.00", "西药费": "900.00"},
    "入院日期": "2026-01-05", "出院日期": "2026-01-20", "医疗类型": "住院", "治疗类别": "常规",
}


def test_ok_pagination(monkeypatch):
    monkeypatch.setenv("VENDOR_BASE_URL", "http://vendor.local")
    monkeypatch.setenv("VENDOR_TOKEN", "tk")

    def req(url, method, headers):
        page = 2 if "page=2" in url else 1
        return 200, {"code": "0", "items": [ITEM], "has_more": page == 1}

    result = fetch_increments("2026Q1", requester=req)
    assert len(result.batch.rows) == 2
    assert not result.partial


def test_receipt_error_code(monkeypatch):
    monkeypatch.setenv("VENDOR_BASE_URL", "http://vendor.local")
    def req(url, method, headers):
        return 200, {"code": "E5003", "message": "厂商业务错误", "items": [], "has_more": False}
    result = fetch_increments("2026Q1", requester=req)
    assert result.partial
    assert any(e.code == "VENDOR_ERROR_CODE" for e in result.receipt_errors)


def test_timeout(monkeypatch):
    monkeypatch.setenv("VENDOR_BASE_URL", "http://vendor.local")
    def req(url, method, headers):
        raise TimeoutError("timeout")
    result = fetch_increments("2026Q1", requester=req)
    assert result.partial
    assert any(i.code == "VENDOR_TIMEOUT" for i in result.batch.issues)


def test_partial_success_marks_failed_items(monkeypatch):
    monkeypatch.setenv("VENDOR_BASE_URL", "http://vendor.local")
    failed = dict(ITEM, 清单流水号="LIST-FAIL", status="failed", id="item-2")
    def req(url, method, headers):
        return 200, {"code": "0", "items": [ITEM, failed], "has_more": False}
    result = fetch_increments("2026Q1", requester=req)
    assert result.partial
    assert len(result.failed_items) == 1
    assert len(result.batch.rows) == 1


def test_idempotent_replay_no_duplicate(monkeypatch):
    monkeypatch.setenv("VENDOR_BASE_URL", "http://vendor.local")
    def req(url, method, headers):
        assert "Idempotency-Key" in headers
        return 200, {"code": "0", "items": [ITEM], "has_more": False, "idempotent_replay": True}
    result = fetch_increments("2026Q1", requester=req, idempotency_key="sha256-key")
    assert result.idempotent_replay
    assert len(result.batch.rows) == 1  # 幂等重投不新增条目


def test_hl7_oru_parsing():
    msg = (
        "MSH|^~\\&|HIS|H|VENDOR|V|20260105||ORU^R01|1|P|2.3\n"
        "PID|1||LIST-HL7-0001||患者占位\n"
        "PV1|1|I|心血管内科\n"
        "OBR|1||CV13||2026Q1\n"
        "OBX|1|NM|床位费||100.00\n"
        "OBX|2|NM|西药费||900.00\n"
        "OBX|3|NM|金额合计||1000.00\n"
        "NTE|1||end\n"
    )
    batch = parse_hl7_oru(msg)
    assert len(batch.rows) == 1
    assert batch.rows[0].list_no == "LIST-HL7-0001"
    assert batch.rows[0].dept_name == "心血管内科"
