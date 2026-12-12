"""R6 出站载荷字段白名单护栏：禁考核扣款 / 绩效挂钩 / 处罚建议。

写回协作平台的待办载荷只允许白名单字段；命中禁用字段直接拒绝发送并记 GUARD_BLOCKED，
不做静默改字段后照发。依据：医保办发〔2024〕二（一）。
"""
from __future__ import annotations

from dataclasses import dataclass

ALLOWED_FIELDS = (
    "todo_id", "title", "body", "assignee", "due_date", "source_ref", "basis_summary",
)
BANNED_KEYWORDS = ("考核扣款", "绩效挂钩", "处罚建议", "扣款建议", "绩效分配", "罚款", "扣罚")


@dataclass(frozen=True)
class GuardDecision:
    allowed: bool
    hit_fields: tuple[str, ...] = ()
    error_code: str = ""

    def describe(self) -> str:
        if self.allowed:
            return "载荷字段白名单校验通过"
        return f"GUARD_BLOCKED：命中禁用字段 {'、'.join(self.hit_fields)}，未外发"


def check_payload(payload: dict) -> GuardDecision:
    """校验出站载荷。命中禁用字段 → 拒绝（allowed=False）。"""
    hits: list[str] = []
    for key, value in payload.items():
        if key not in ALLOWED_FIELDS:
            hits.append(f"非白名单字段:{key}")
            continue
        text = str(value)
        for kw in BANNED_KEYWORDS:
            if kw in text:
                hits.append(f"{key}含禁用词:{kw}")
                break
    if hits:
        return GuardDecision(False, tuple(hits), "GUARD_BLOCKED")
    return GuardDecision(True)
