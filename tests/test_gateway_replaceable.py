"""T29 模型服务可替换：换 base_url 指向替身端点，业务行为不变。"""
from __future__ import annotations

from settlement_impact.config import ModelConfig
from settlement_impact.gateway.client import ModelGateway
from settlement_impact.gateway.robust_json import RobustJSONParser


def _config(base_url: str) -> ModelConfig:
    return ModelConfig(base_url=base_url, api_key="k", model="qwen", timeout=60, max_retries=1)


def test_same_behavior_across_two_endpoints():
    """两个不同地址的替身端点返回同一 OpenAI-compatible 报文，业务结果逐字段不变。"""
    content = '{"verdict": "待核实", "reason": "缺院内成本侧依据"}'

    def make_requester(url_log):
        def req(url, headers, body):
            url_log.append(url)
            return 200, {
                "choices": [{"message": {"content": content}}],
                "usage": {"total_tokens": 7},
            }
        return req

    logs = ([], [])
    results = []
    for base, log in (("http://endpoint-a.local/v1", logs[0]), ("http://endpoint-b.local/v1", logs[1])):
        gw = ModelGateway(_config(base), requester=make_requester(log))
        result = gw.invoke([{"role": "user", "content": "判定这条差异"}])
        parsed = RobustJSONParser().parse(result.content)
        results.append((result, parsed.value))

    # 业务行为不变：内容、解析值、token、模型名一致
    assert results[0][0].content == results[1][0].content == content
    assert results[0][1] == results[1][1] == {"verdict": "待核实", "reason": "缺院内成本侧依据"}
    assert results[0][0].tokens == results[1][0].tokens == 7
    assert results[0][0].model == results[1][0].model == "qwen"
    # base_url 确实被替换，请求打到不同地址
    assert logs[0][0].startswith("http://endpoint-a.local/v1")
    assert logs[1][0].startswith("http://endpoint-b.local/v1")
    assert logs[0][0] != logs[1][0]


def test_audit_meta_records_replaced_endpoint():
    captured = []

    def req(url, headers, body):
        captured.append(url)
        return 200, {"choices": [{"message": {"content": "{}"}}], "usage": {"total_tokens": 1}}

    gw = ModelGateway(_config("http://replaceable.local/v1"), requester=req)
    meta = gw.invoke([{"role": "user", "content": "x"}]).audit_meta()
    assert meta["base_url"] == "http://replaceable.local/v1"
    assert captured[0].startswith(meta["base_url"])
