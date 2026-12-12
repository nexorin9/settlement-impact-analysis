"""差异清单 CSV 导出契约：列序固定 + 状态枚举固定 + 下游可复用。

结算专员把清单贴进经营分析会材料或另存给财务科，导出格式必须稳定：
列序固定、状态枚举固定、依据摘要可读（含行号与条款号）、金额两位小数、
空值留空不写 0、UTF-8 BOM 写出以便 Excel 直接打开。
同一输入两次导出字节一致。
"""
from __future__ import annotations

import csv
import hashlib
from decimal import Decimal
from pathlib import Path
from typing import Sequence

# 固定列序（下游表格按此序读取，不得微变）
EXPORT_CONTRACT_COLUMNS: tuple[str, ...] = (
    "结算期间", "科室", "病组码", "金额合计", "院内成本额", "差额",
    "差异类型", "归因候选数", "状态", "依据摘要", "确认人", "确认时间",
)

# 状态枚举与中文标签（导出用中文标签且可回读）
STATE_LABELS: dict[str, str] = {
    "可判定-差异": "可判定-差异",
    "可判定-一致": "可判定-一致",
    "待核实": "待核实",
    "应排除": "应排除",
}
VALID_STATES = frozenset(STATE_LABELS)
REVERSE_STATE_LABELS = {v: k for k, v in STATE_LABELS.items()}


def _money(value: object) -> str:
    """金额两位小数；空值留空，不写 0。"""
    if value is None or value == "":
        return ""
    try:
        return f"{Decimal(str(value)):.2f}"
    except Exception:
        return str(value)


def _basis_summary(anchors: Sequence[dict]) -> str:
    """依据摘要含行号与条款号，可点回。"""
    parts = []
    for a in anchors:
        parts.append(f"{a.get('label','依据')}({a.get('source_ref','')} {a.get('locator','')})")
    return "｜".join(parts)


def normalize_row(row: dict) -> dict[str, str]:
    """把一条差异 dict 归一成契约列（缺字段留空）。"""
    state = str(row.get("状态", ""))
    return {
        "结算期间": str(row.get("结算期间", "")),
        "科室": str(row.get("科室", row.get("科别", ""))),
        "病组码": str(row.get("病组码", "")),
        "金额合计": _money(row.get("金额合计")),
        "院内成本额": _money(row.get("院内成本额")),
        "差额": _money(row.get("差额", row.get("勾稽差额"))),
        "差异类型": str(row.get("差异类型", "")),
        "归因候选数": str(row.get("归因候选数", "")),
        "状态": STATE_LABELS.get(state, state),
        "依据摘要": row.get("依据摘要") or _basis_summary(row.get("anchors", [])),
        "确认人": str(row.get("确认人", "")),
        "确认时间": str(row.get("确认时间", "")),
    }


def export_contract_csv(rows: Sequence[dict], path: str | Path) -> Path:
    """按固定列序导出，UTF-8 BOM。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(EXPORT_CONTRACT_COLUMNS)
        for row in rows:
            norm = normalize_row(row)
            w.writerow([norm[c] for c in EXPORT_CONTRACT_COLUMNS])
    return p


def export_bytes(rows: Sequence[dict]) -> bytes:
    """导出为字节（不落盘），用于幂等字节一致断言。"""
    import io

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(EXPORT_CONTRACT_COLUMNS)
    for row in rows:
        norm = normalize_row(row)
        w.writerow([norm[c] for c in EXPORT_CONTRACT_COLUMNS])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def content_hash(rows: Sequence[dict]) -> str:
    return hashlib.sha256(export_bytes(rows)).hexdigest()
