"""OpenAI-compatible 单一 ModelGateway（httpx，不绑厂商 SDK）。

配置 $MODEL_BASE_URL / $MODEL_API_KEY / $MODEL_NAME / $MODEL_TIMEOUT / $MODEL_MAX_RETRIES
全部环境变量化，无默认密钥。超时 / 连接失败 / 5xx 指数退避重试且有上限；
4xx 不重试直接降级并记错误码。业务层只调本网关，不碰厂商 SDK。
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Callable, Mapping

from ..config import ModelConfig

# 请求器协议：httpx 风格，返回 (status_code, json_body)。测试替身注入。
Requester = Callable[[str, Mapping[str, str], dict], tuple[int, dict]]


class ModelGatewayError(RuntimeError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


@dataclass
class InvokeResult:
    """一次模型调用的结构化结果 + 可审计元数据。"""

    content: str
    model: str
    base_url: str
    request_id: str
    latency_ms: int
    tokens: int
    retries: int
    degrade_tier: str = ""

    def audit_meta(self) -> dict:
        return {
            "model": self.model, "base_url": self.base_url,
            "request_id": self.request_id, "latency_ms": self.latency_ms,
            "tokens": self.tokens, "retries": self.retries,
            "degrade_tier": self.degrade_tier,
        }


def _default_requester(url: str, headers: Mapping[str, str], body: dict) -> tuple[int, dict]:
    import httpx

    resp = httpx.post(url, headers=dict(headers), json=body, timeout=30.0)
    return resp.status_code, resp.json()


class ModelGateway:
    """OpenAI-compatible chat completions 客户端。"""

    def __init__(self, config: ModelConfig | None = None, requester: Requester | None = None):
        self.config = config or ModelConfig.from_env()
        self.requester = requester or _default_requester

    def _url(self) -> str:
        return f"{self.config.base_url}/chat/completions"

    def invoke(
        self,
        messages: list[dict],
        temperature: float = 0.0,
        _sleep: Callable[[float], None] = time.sleep,
    ) -> InvokeResult:
        """调用模型；超时/5xx 指数退避重试，4xx 不重试。"""
        missing = self.config.missing()
        if missing:
            raise ModelGatewayError("MODEL_4XX", "模型端点缺配置：" + "、".join(missing))
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.config.model,
            "messages": messages,
            "temperature": temperature,
        }
        request_id = "req-" + uuid.uuid4().hex[:12]
        started = time.monotonic()
        retries = 0
        last_error = ""
        while True:
            try:
                status, payload = self.requester(self._url(), headers, body)
            except (TimeoutError, ConnectionError) as exc:
                last_error = str(exc)
                if retries < self.config.max_retries:
                    _sleep(min(2 ** retries, 8))
                    retries += 1
                    continue
                raise ModelGatewayError("MODEL_TIMEOUT", f"模型端点超时/连接失败：{last_error}") from exc

            if status < 400:
                latency_ms = int((time.monotonic() - started) * 1000)
                choice = (payload.get("choices") or [{}])[0]
                content = (choice.get("message") or {}).get("content", "")
                usage = payload.get("usage") or {}
                return InvokeResult(
                    content=content, model=self.config.model, base_url=self.config.base_url,
                    request_id=request_id, latency_ms=latency_ms,
                    tokens=int(usage.get("total_tokens", 0)), retries=retries,
                )
            if 400 <= status < 500:
                raise ModelGatewayError("MODEL_4XX", f"模型端点 4xx（不重试）：status={status} {payload}")
            # 5xx 退避重试
            last_error = f"status={status} {payload}"
            if retries < self.config.max_retries:
                _sleep(min(2 ** retries, 8))
                retries += 1
                continue
            raise ModelGatewayError("MODEL_5XX", f"模型端点 5xx 重试耗尽：{last_error}")

    def invoke_json(self, messages: list[dict], **kw) -> tuple[InvokeResult, str]:
        """调用并返回原始内容串；JSON 解析交给唯一入口 robust_json。"""
        result = self.invoke(messages, **kw)
        return result, result.content
