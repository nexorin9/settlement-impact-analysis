"""IR 结构校验：每章必备标题 / 依据锚点 / 状态标签；缺锚点记 IR_INVALID。

不出半成品材料：校验失败的章节不进渲染。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..canonical import EvidenceAnchor


class IRInvalidError(ValueError):
    code = "IR_INVALID"


@dataclass
class IRSection:
    """一章的中间表示。"""

    slug: str
    order: int
    depth: int
    title: str
    anchors: tuple[EvidenceAnchor, ...] = ()
    state_label: str = ""
    diff_refs: tuple[str, ...] = ()
    body: str = ""


@dataclass
class IRDocument:
    title: str
    sections: list[IRSection] = field(default_factory=list)


def validate_ir(doc: IRDocument) -> tuple[bool, list[str]]:
    """校验每章必备标题 / 依据锚点 / 状态标签。返回 (是否通过, 错误清单)。"""
    errors: list[str] = []
    if not doc.title.strip():
        errors.append("文档缺标题")
    for sec in doc.sections:
        if not sec.title.strip():
            errors.append(f"第 {sec.order} 章缺标题")
        if not sec.anchors:
            errors.append(f"第 {sec.order} 章「{sec.title}」缺依据锚点（IR_INVALID）")
        if not sec.state_label.strip():
            errors.append(f"第 {sec.order} 章「{sec.title}」缺状态标签")
    return not errors, errors


def validate_or_raise(doc: IRDocument) -> None:
    ok, errors = validate_ir(doc)
    if not ok:
        raise IRInvalidError("；".join(errors))
