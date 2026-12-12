"""三形态 conformance：同一份样例走三条路 → 同一内部结构逐字段相等。

文件投递 / HRP 只读视图 / 正式接口三条路归一后，差异只能来自口径，不能来自结构。
本模块逐字段比对 SettlementRow 与 CostRow，列出差异字段名与两侧取值。
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Iterable, Mapping, Sequence

from ..canonical import CostRow, SettlementRow

# 参与逐字段对拍的结构字段（raw / 行号 / 缺列等来源相关字段不参与）
SETTLEMENT_FIELDS = [
    f.name for f in fields(SettlementRow)
    if f.name not in ("raw", "source_row_no", "missing_columns")
]
COST_FIELDS = [f.name for f in fields(CostRow) if f.name != "source_row_no"]


@dataclass(frozen=True)
class FieldDiff:
    """一个字段在两侧不一致：字段名 + 两侧取值。"""

    field: str
    left: object
    right: object

    def describe(self) -> str:
        return f"{self.field}：左={self.left!r}｜右={self.right!r}"


@dataclass
class ConformanceResult:
    """对拍结果：差异清单 + 是否逐字段相等。"""

    diffs: list[FieldDiff]
    compared_rows: int = 0

    @property
    def equal(self) -> bool:
        return not self.diffs

    def summary(self) -> str:
        if self.equal:
            return f"逐字段相等（{self.compared_rows} 行）"
        return f"发现 {len(self.diffs)} 处字段差异：" + "；".join(d.describe() for d in self.diffs[:5])


def _as_dict(obj: object) -> dict[str, object]:
    return {f.name: getattr(obj, f.name) for f in fields(obj)}  # type: ignore[arg-type]


def _norm(value: object) -> object:
    """结构等价归一化：Mapping 转稳定 dict，Decimal 保精度但统一类型比较。"""
    if isinstance(value, Mapping):
        return {str(k): _norm(v) for k, v in sorted(value.items(), key=lambda x: str(x[0]))}
    if isinstance(value, (tuple, list)):
        return tuple(_norm(v) for v in value)
    return value


def compare_settlement_rows(
    left: Sequence[SettlementRow],
    right: Sequence[SettlementRow],
    key_field: str = "list_no",
) -> ConformanceResult:
    """按权威标识（清单流水号）对齐两侧行，逐字段比对。"""
    diffs: list[FieldDiff] = []
    left_map = {getattr(r, key_field): r for r in left}
    right_map = {getattr(r, key_field): r for r in right}
    all_keys = sorted(set(left_map) | set(right_map))
    for key in all_keys:
        if key not in right_map:
            diffs.append(FieldDiff(f"{key_field}[{key}]", "存在", "缺失"))
            continue
        if key not in left_map:
            diffs.append(FieldDiff(f"{key_field}[{key}]", "缺失", "存在"))
            continue
        l, r = _as_dict(left_map[key]), _as_dict(right_map[key])
        for field in SETTLEMENT_FIELDS:
            lv, rv = _norm(l.get(field)), _norm(r.get(field))
            if lv == rv:
                continue
            # Mapping 字段（如 fees）递归展开到子键，差异定位到具体费用项
            if isinstance(l.get(field), Mapping) and isinstance(r.get(field), Mapping):
                lmap, rmap = l[field], r[field]
                for sub in sorted(set(lmap) | set(rmap), key=str):
                    if _norm(lmap.get(sub)) != _norm(rmap.get(sub)):
                        diffs.append(FieldDiff(f"{key}.{field}.{sub}", lmap.get(sub), rmap.get(sub)))
            else:
                diffs.append(FieldDiff(f"{key}.{field}", lv, rv))
    return ConformanceResult(diffs=diffs, compared_rows=len(all_keys))


def compare_cost_rows(
    left: Sequence[CostRow],
    right: Sequence[CostRow],
    key_fields: Sequence[str] = ("period", "dept_code", "account_code", "voucher_no"),
) -> ConformanceResult:
    """成本侧按会计凭证 + 科目 + 科室 + 期间对齐，逐字段比对。"""
    diffs: list[FieldDiff] = []

    def key_of(r: CostRow) -> tuple:
        return tuple(getattr(r, f) for f in key_fields)

    left_map = {key_of(r): r for r in left}
    right_map = {key_of(r): r for r in right}
    all_keys = sorted(set(left_map) | set(right_map), key=lambda k: tuple(str(x) for x in k))
    for key in all_keys:
        if key not in right_map or key not in left_map:
            diffs.append(FieldDiff(f"key={key}", key in left_map, key in right_map))
            continue
        l, r = _as_dict(left_map[key]), _as_dict(right_map[key])
        for field in COST_FIELDS:
            lv, rv = _norm(l.get(field)), _norm(r.get(field))
            if lv != rv:
                diffs.append(FieldDiff(f"{key}.{field}", lv, rv))
    return ConformanceResult(diffs=diffs, compared_rows=len(all_keys))
