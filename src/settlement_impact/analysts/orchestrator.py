"""三分析员并行编排：对同一批差异举证，按口径分桶去重压缩（50 条/次护栏）。"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import clinical, financial, policy
from .base import AnalysisNote, DedupResult, MAX_CLUSTERED_RESULTS, deduplicate_and_compress


@dataclass
class OrchestrationResult:
    notes: list[AnalysisNote]
    dedup: DedupResult
    per_analyst: dict[str, list[AnalysisNote]] = field(default_factory=dict)

    @property
    def analyst_count(self) -> int:
        return len(self.per_analyst)


def run_analysts(
    cases: list[dict],
    cost_index: dict[str, list[dict]] | None = None,
    clause_index: dict[str, str] | None = None,
    limit: int = MAX_CLUSTERED_RESULTS,
) -> OrchestrationResult:
    cost_index = cost_index or {}
    clause_index = clause_index or {}
    all_notes: list[AnalysisNote] = []
    per: dict[str, list[AnalysisNote]] = {"financial": [], "clinical": [], "policy": []}
    for case in cases:
        cid = case.get("case_id", "")
        inp = case.get("input", case)
        notes = [
            financial.analyze(cid, cost_rows=cost_index.get(cid, [])),
            clinical.analyze(cid, drg_code=inp.get("病组码", ""),
                             settlement_row_ref=f"settlement_row:{cid}"),
            policy.analyze(cid, clause_ref=clause_index.get(cid, "")),
        ]
        for n in notes:
            all_notes.append(n)
            per[n.analyst].append(n)
    return OrchestrationResult(
        notes=all_notes,
        dedup=deduplicate_and_compress(all_notes, limit=limit),
        per_analyst=per,
    )
