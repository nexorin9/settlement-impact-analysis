"""分析主路径：受控探查 → 规则判定 → 三处依据锚点装配 → 差异清单。

对应源产品「受控探查 → 结果装配 → 报告」主路径的医院侧改写：
探查先校验再执行、计划不可用即降级为确定性默认计划；判定只依据规则算子，
每条结论必须带依据锚点；产物是逐行可核对的差异清单。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Mapping, Sequence

from .adapters.cost_side import CostRow, index_by_dept_period_drg, read_cost_rows
from .adapters.file_settlement import read_settlement_batch
from .canonical import BatchMeta, CostRow as CostRowType, SettlementRow
from .core.anchors import assemble_anchors, ensure_basis, missing_anchor_kinds
from .core.probe import ProbePlan, ProbeResult, resolve_probe_plan, run_probe
from .core.rules import fee_tolerance
from .core.verdict import (
    VERDICT_CONSISTENT,
    VERDICT_DIFFERENT,
    VERDICT_PENDING,
    Verdict,
    run_rules,
)
from .dictionaries.policy_seed import clause_for
from .errors import Issue

DEFAULT_RULES: tuple[str, ...] = ("R1", "R5")
DEFAULT_PROBE_SPEC: Mapping[str, object] = {
    "dimension": "科室×期间",
    "filters": (),
    "target": "清算反馈文件",
    "expected_output": "逐行勾稽差异清单",
}


@dataclass
class RowFinding:
    """一行的分析结论（判定 + 依据 + 锚点 + 成本侧差额）。"""

    row: SettlementRow
    verdict: Verdict
    fee_sum: Decimal
    fee_diff: Decimal
    cost_amount: Decimal | None
    cost_diff: Decimal | None
    flags: tuple[str, ...] = ()
    basis_note: str = ""


@dataclass
class AnalysisResult:
    """一次分析的完整结果。"""

    meta: BatchMeta
    probe: ProbeResult
    findings: list[RowFinding] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    cost_rows: list[CostRow] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for finding in self.findings:
            counts[finding.verdict.verdict] = counts.get(finding.verdict.verdict, 0) + 1
        return counts

    def issue_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for issue in self.issues:
            counts[issue.code] = counts.get(issue.code, 0) + 1
        return counts


def _pick_governing(outcomes: Sequence) -> object:
    """多规则命中时的取舍：待核实 > 差异 > 一致。

    「待核实」优先于「差异」：待核实表示这一行在本批次口径下得不出结论，
    结论不成立时先把它交给人，不拿一条待核实的差异充数（与 R2 拒判同理）。
    同一档内取后一条规则（更具体的检查项优先）。
    """
    if not outcomes:
        return None
    for verdict in (VERDICT_PENDING, VERDICT_DIFFERENT, VERDICT_CONSISTENT):
        matched = [o for o in outcomes if o.verdict == verdict]
        if matched:
            return matched[-1]
    return outcomes[-1]


def analyze_batch(
    input_path: str | Path,
    cost_path: str | Path | None = None,
    rules: Sequence[str] = DEFAULT_RULES,
    probe_spec: Mapping[str, object] | None = None,
) -> AnalysisResult:
    """跑一个批次：读清算反馈 → 受控探查 → 规则判定 → 装配依据锚点。"""
    meta, settlement_rows, issues = read_settlement_batch(input_path)

    cost_rows: list[CostRow] = []
    if cost_path is not None:
        cost_rows, cost_issues = read_cost_rows(cost_path)
        issues.extend(cost_issues)
    cost_index = index_by_dept_period_drg(cost_rows)

    plan, note = resolve_probe_plan(dict(probe_spec or DEFAULT_PROBE_SPEC))
    if note:
        issues.append(Issue("PROBE_PLAN_INVALID", note))
    probe = run_probe(settlement_rows, meta, plan, note=note)

    source_name = Path(input_path).name
    cost_source_name = Path(cost_path).name if cost_path else "（未接入成本侧）"

    findings: list[RowFinding] = []
    for row in probe.rows:
        outcomes = run_rules(row, meta, rules)
        governing = _pick_governing(outcomes)
        if governing is None:
            continue

        flags = tuple(o.rule_id for o in outcomes if o.triggered)
        matched = cost_index.get((row.period, row.dept_name, row.drg_code), [])
        clause = clause_for(governing.rule_id)
        anchors = assemble_anchors(row, matched, clause, source_name, cost_source_name)

        gaps = list(governing.gaps)
        missing = missing_anchor_kinds(anchors)
        if missing:
            gaps.extend(missing)

        ok, gate_note = ensure_basis(anchors)
        verdict_value = governing.verdict
        if not ok:
            verdict_value = VERDICT_PENDING
            gaps.append(gate_note)

        fee_sum = sum(row.fees.values(), Decimal("0"))
        fee_diff = row.total_amount - fee_sum
        cost_amount = sum((c.amount for c in matched), Decimal("0")) if matched else None
        cost_diff = (cost_amount - row.total_amount) if cost_amount is not None else None

        verdict = Verdict(
            rule_id=governing.rule_id,
            verdict=verdict_value,
            basis=governing.basis,
            reason=governing.reason,
            anchors=anchors,
            gaps=tuple(dict.fromkeys(gaps)),
        )
        findings.append(
            RowFinding(
                row=row,
                verdict=verdict,
                fee_sum=fee_sum,
                fee_diff=fee_diff,
                cost_amount=cost_amount,
                cost_diff=cost_diff,
                flags=flags,
                basis_note=governing.basis_note,
            )
        )

    return AnalysisResult(
        meta=meta,
        probe=probe,
        findings=findings,
        issues=issues,
        cost_rows=cost_rows,
    )
