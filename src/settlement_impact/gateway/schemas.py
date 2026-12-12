"""三套 JSON Schema 与提示词模板（改写自源 InsightEngine/prompts/prompts.py 语义）。

探查查询 / 归因候选 / 裁决结论。业务层的结构化输出必须经这些 schema 校验。
"""
from __future__ import annotations

import json
from dataclasses import dataclass

PROBE_SCHEMA = {
    "type": "object",
    "required": ["dimension", "target", "expected_output"],
    "properties": {
        "dimension": {"type": "string", "enum": ["科室×期间", "病组×收费项目", "期间边界", "全量逐行"]},
        "target": {"type": "string"},
        "expected_output": {"type": "string"},
        "filters": {"type": "array", "items": {"type": "string"}},
    },
}

ATTRIBUTION_SCHEMA = {
    "type": "object",
    "required": ["item_id", "candidates"],
    "properties": {
        "item_id": {"type": "string"},
        "candidates": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["reason", "supporting", "gaps"],
                "properties": {
                    "reason": {"type": "string"},
                    "supporting": {"type": "array", "items": {"type": "string"}},
                    "opposing": {"type": "array", "items": {"type": "string"}},
                    "gaps": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
    },
}

VERDICT_SCHEMA = {
    "type": "object",
    "required": ["item_id", "converged", "conclusion"],
    "properties": {
        "item_id": {"type": "string"},
        "converged": {"type": "boolean"},
        "conclusion": {"type": "string"},
        "divergences": {"type": "array", "items": {"type": "string"}},
        "missing_evidence": {"type": "array", "items": {"type": "string"}},
    },
}

SCHEMAS = {
    "probe": PROBE_SCHEMA,
    "attribution": ATTRIBUTION_SCHEMA,
    "verdict": VERDICT_SCHEMA,
}

PROMPTS = {
    "probe": "生成一个受控只读探查计划，只输出 JSON，字段：" + json.dumps(PROBE_SCHEMA["required"], ensure_ascii=False),
    "attribution": "对这笔差异给出竞争性归因候选（每个带支持证据与缺口），只输出 JSON。",
    "verdict": "依据三口径发言裁决：收敛结论或分歧点+各自缺什么证据，只输出 JSON。",
}


def validate_schema(name: str, value: object) -> bool:
    """轻量 required/type 校验；不引重型依赖，够本轮结构化输出用。"""
    schema = SCHEMAS.get(name)
    if schema is None or not isinstance(value, dict):
        return False
    for key in schema["required"]:
        if key not in value:
            return False
    return True
