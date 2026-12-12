"""T29 鲁棒 JSON 三类本地修复 + 失败抛错 + 可替换端点。"""
import pytest
from settlement_impact.gateway.robust_json import RobustJSONParser, JsonUnparseableError
from settlement_impact.gateway.schemas import validate_schema, SCHEMAS
from settlement_impact.gateway.audit import CallAudit
from settlement_impact.gateway.client import InvokeResult

def test_missing_comma_fixed():
    raw = '{"a": 1\n"b": 2}'
    r = RobustJSONParser().parse(raw)
    assert r.value == {"a":1,"b":2} and r.method in ("local","json_repair")

def test_unbalanced_brackets_fixed():
    raw = '{"a": {"b": 1}'
    r = RobustJSONParser().parse(raw)
    assert r.value == {"a":{"b":1}}

def test_trailing_comma_fixed():
    raw = '{"a": 1,}'
    r = RobustJSONParser().parse(raw)
    assert r.value == {"a":1} and r.repaired

def test_raw_json_no_repair():
    r = RobustJSONParser().parse('{"a": 1}')
    assert r.method == "raw" and not r.repaired

def test_unparseable_raises():
    with pytest.raises(JsonUnparseableError) as e:
        RobustJSONParser().parse("完全不是JSON的文本")
    assert e.value.code == "MODEL_JSON_UNPARSEABLE"

def test_llm_repair_fallback():
    parser = RobustJSONParser(llm_repair=lambda raw: '{"fixed": true}')
    r = parser.parse("坏掉的<<<")
    assert r.value == {"fixed": True} and r.method == "llm"

def test_three_schemas_present_and_validate():
    assert set(SCHEMAS) == {"probe","attribution","verdict"}
    assert validate_schema("probe", {"dimension":"科室×期间","target":"v","expected_output":"x"})
    assert not validate_schema("probe", {"dimension":"x"})

def test_call_audit_has_seven_fields():
    res = InvokeResult("x","qwen","http://x","req-1",120,42,1)
    d = CallAudit.from_result(res).to_dict()
    for k in ("model","base_url","request_id","latency_ms","tokens","retries","degrade_tier"):
        assert k in d

def test_replaceable_base_url_behavior_unchanged():
    from settlement_impact.config import ModelConfig
    from settlement_impact.gateway.client import ModelGateway
    body = ok = (200, {"choices":[{"message":{"content":"same"}}],"usage":{}})
    for url in ("http://a/v1","http://b/v1"):
        gw = ModelGateway(ModelConfig(base_url=url, api_key="k", model="m"), requester=lambda u,h,b: ok)
        assert gw.invoke([{"role":"user","content":"x"}], _sleep=lambda s:None).content == "same"
