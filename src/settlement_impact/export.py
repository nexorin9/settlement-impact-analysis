"""差异清单导出（CSV）。

导出契约在导出契约任务中固化；本轮先落一版可核对、可回读的列序。
写出用 UTF-8 BOM，Excel 直接双击可打开，金额两位小数、空值留空不写 0。
"""
from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path
from typing import Sequence

from .analysis import AnalysisResult, RowFinding
from .core.verdict import VERDICT_CONSISTENT, VERDICT_DIFFERENT, VERDICT_EXCLUDED, VERDICT_PENDING

EXPORT_COLUMNS: tuple[str, ...] = (
    "结算清单流水号", "结算期间", "科别", "病组码", "金额合计", "费用分项合计", "勾稽差额",
    "院内成本额", "差额", "差异类型", "判定", "分流", "依据规则", "依据文件", "依据文号",
    "依据条款", "依据强度", "依据原文", "依据摘要", "缺口说明",
)

DIFF_TYPE_BY_RULE: dict[str, str] = {
    "R1": "结算期间与批次反馈粒度不符",
    "R5": "清单费用勾稽不符",
}


def _money(value: Decimal | None) -> str:
    if value is None:
        return ""
    return f"{value:.2f}"


def _diff_type(finding: RowFinding) -> str:
    if finding.verdict.verdict == VERDICT_CONSISTENT:
        return "无差异"
    if finding.verdict.verdict == VERDICT_EXCLUDED:
        return "已排除"
    if finding.verdict.verdict == VERDICT_PENDING:
        if finding.row.missing_columns:
            return "费用分项缺列，勾稽不可判"
        # 待核实的行若同时命中差异规则，把差异类型写出来，但不据此出结论
        for rule_id in finding.flags:
            if rule_id in DIFF_TYPE_BY_RULE and rule_id != finding.verdict.rule_id:
                return f"{DIFF_TYPE_BY_RULE[rule_id]}（结论待人工核实）"
        return DIFF_TYPE_BY_RULE.get(finding.verdict.rule_id, "待核实")
    return DIFF_TYPE_BY_RULE.get(finding.verdict.rule_id, "差异")


def _basis_summary(finding: RowFinding) -> str:
    parts = []
    for anchor in finding.verdict.anchors:
        parts.append(f"{anchor.label}（{anchor.source_ref} {anchor.locator}）")
    return "｜".join(parts)


def _gap_note(finding: RowFinding) -> str:
    parts = list(finding.verdict.gaps)
    if finding.basis_note and finding.verdict.verdict != VERDICT_CONSISTENT:
        parts.append(finding.basis_note)
    return "；".join(dict.fromkeys(parts))


def finding_to_row(finding: RowFinding) -> list[str]:
    """一条结论 → 一行导出记录。"""
    row = finding.row
    verdict = finding.verdict
    return [
        row.list_no,
        row.period,
        row.dept_name,
        row.drg_code,
        _money(row.total_amount),
        _money(finding.fee_sum),
        _money(finding.fee_diff),
        _money(finding.cost_amount),
        _money(finding.cost_diff),
        _diff_type(finding),
        verdict.verdict,
        verdict.lane,
        verdict.rule_id,
        verdict.basis.file,
        verdict.basis.doc_no,
        verdict.basis.clause,
        verdict.basis.basis_status,
        verdict.basis.quote,
        _basis_summary(finding),
        _gap_note(finding),
    ]


def write_verdicts_csv(result: AnalysisResult, path: str | Path) -> Path:
    """写出差异清单 CSV，返回落盘路径。"""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(EXPORT_COLUMNS)
        for finding in result.findings:
            writer.writerow(finding_to_row(finding))
    return out_path
