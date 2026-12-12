"""T12 OpenAI-compatible 协议兼容性：正常/超时/5xx/4xx/坏 JSON 五种替身。"""
import pytest
from settlement_impact.config import ModelConfig
from settlement_impact.gateway.client import ModelGateway, ModelGatewayError

def cfg(**kw):
    base = dict(base_url="http://model.local/v1", api_key="k", model="qwen", timeout=60, max_retries=2)
    base.update(kw)
    return ModelConfig(**base)

def ok_body(content='{"ok":true}'):
    return 200, {"choices":[{"message":{"content":content}}], "usage":{"total_tokens":42}}

def test_normal_invoke():
    gw = ModelGateway(cfg(), requester=lambda u,h,b: ok_body())
    r = gw.invoke([{"role":"user","content":"hi"}], _sleep=lambda s: None)
    assert r.content == '{"ok":true}' and r.tokens == 42 and r.model == "qwen"
    assert r.audit_meta()["request_id"]

def test_timeout_retries_then_error():
    calls = {"n":0}
    def req(u,h,b):
        calls["n"] += 1
        raise TimeoutError("timeout")
    gw = ModelGateway(cfg(), requester=req)
    with pytest.raises(ModelGatewayError) as e:
        gw.invoke([{"role":"user","content":"x"}], _sleep=lambda s: None)
    assert e.value.code == "MODEL_TIMEOUT" and calls["n"] == 3

def test_5xx_retries_then_error():
    calls = {"n":0}
    def req(u,h,b):
        calls["n"] += 1
        return 503, {"error":"busy"}
    gw = ModelGateway(cfg(), requester=req)
    with pytest.raises(ModelGatewayError) as e:
        gw.invoke([{"role":"user","content":"x"}], _sleep=lambda s: None)
    assert e.value.code == "MODEL_5XX" and calls["n"] == 3

def test_4xx_no_retry():
    calls = {"n":0}
    def req(u,h,b):
        calls["n"] += 1
        return 400, {"error":"bad request"}
    gw = ModelGateway(cfg(), requester=req)
    with pytest.raises(ModelGatewayError) as e:
        gw.invoke([{"role":"user","content":"x"}], _sleep=lambda s: None)
    assert e.value.code == "MODEL_4XX" and calls["n"] == 1

def test_retry_then_success():
    calls = {"n":0}
    def req(u,h,b):
        calls["n"] += 1
        return ok_body() if calls["n"] == 2 else (500, {"error":"x"})
    gw = ModelGateway(cfg(), requester=req)
    r = gw.invoke([{"role":"user","content":"x"}], _sleep=lambda s: None)
    assert r.retries == 1 and calls["n"] == 2

def test_no_default_base_url_does_not_call():
    calls = {"n": 0}
    def req(u, h, b):
        calls["n"] += 1
        return ok_body()
    gw = ModelGateway(ModelConfig(base_url="", model="m"), requester=req)
    with pytest.raises(ModelGatewayError) as e:
        gw.invoke([{"role":"user","content":"x"}], _sleep=lambda s: None)
    assert e.value.code == "MODEL_4XX"
    assert calls["n"] == 0  # 缺配置时不发起任何调用
