"""院内字典条目模型：科别↔HRP 科室编码、14 类费用↔会计科目。

两套映射均为院内自定，权威源是院内维护表，不来自任何官方语料。
basis_status=inferred 的条目必须显式标注「经验推断」，进待确认清单。
"""
from __future__ import annotations

from dataclasses import dataclass

DEPT_CODE = "dept_code"    # 科别 ↔ HRP 科室编码
FEE_14 = "14fee"           # 14 类费用 ↔ 会计科目

VALID_MAPPING_KINDS = (DEPT_CODE, FEE_14)
VALID_BASIS_STATUS = ("official", "inferred")


@dataclass(frozen=True)
class DictEntry:
    """一条字典映射。source_value 是清单侧取值，target_value 是院内目标编码。"""

    mapping_kind: str
    source_value: str
    target_value: str
    version: str
    effective_from: str
    basis_status: str = "inferred"
    source_file: str = ""

    def __post_init__(self) -> None:
        if self.mapping_kind not in VALID_MAPPING_KINDS:
            raise ValueError(f"未知 mapping_kind：{self.mapping_kind}")
        if self.basis_status not in VALID_BASIS_STATUS:
            raise ValueError(f"未知 basis_status：{self.basis_status}")


@dataclass(frozen=True)
class ResolveResult:
    """解析结果：OK / AMBIGUOUS / UNMATCHED。歧义与未匹配一律不静默取一个。"""

    status: str  # OK | AMBIGUOUS | UNMATCHED
    source_value: str
    targets: tuple[str, ...] = ()
    reason: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "OK"
