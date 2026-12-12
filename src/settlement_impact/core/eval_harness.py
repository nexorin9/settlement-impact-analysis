"""混淆矩阵对拍：在 gold 样例集上跑判定内核，产出 precision / recall / 拒判率。

金标准样例的 input 字段与 SettlementRow 同构，harness 逐条构造 SettlementRow +
BatchMeta，调用真实规则算子（R1/R3/R4/R5/R7），按「待核实 > 应排除 > 差异 > 一致」
的取舍选出 governing 判定，再与人工标注的 expected_verdict 对拍。

门槛：precision ≥ 0.90、recall ≥ 0.85、拒判率 ∈ [0.20, 0.45]。
拒判率下限是设计目标（「需人工确认」是产品承诺），不是缺陷。
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Sequence

from ..canonical import FEE_CATEGORIES, BatchMeta, SettlementRow
import settlement_impact.core.rules  # noqa: F401 - 触发规则算子注册副作用
from .verdict import (
    run_rules,
    VERDICT_CONSISTENT,
    VERDICT_DIFFERENT,
    VERDICT_EXCLUDED,
    VERDICT_PENDING,
)

PRECISION_MIN = 0.90
RECALL_MIN = 0.85
REFUSAL_MIN = 0.20
REFUSAL_MAX = 0.45
DEFAULT_RULES = ("R1", "R3", "R4", "R5", "R7")


@dataclass
class MatrixResult:
    tp: int
    fp: int
    fn: int
    tn: int
    should_refuse: int
    wrongly_refused: int
    total: int
    misjudged: list[dict]

    @property
    def precision(self) -> float:
        denom = self.tp + self.fp
        return self.tp / denom if denom else 0.0

    @property
    def recall(self) -> float:
        denom = self.tp + self.fn
        return self.tp / denom if denom else 0.0

    @property
    def refusal_rate(self) -> float:
        return self.should_refuse / self.total if self.total else 0.0

    @property
    def passed(self) -> bool:
        return (
            self.precision >= PRECISION_MIN
            and self.recall >= RECALL_MIN
            and REFUSAL_MIN <= self.refusal_rate <= REFUSAL_MAX
        )

    def to_dict(self) -> dict:
        return {
            "tp": self.tp, "fp": self.fp, "fn": self.fn, "tn": self.tn,
            "should_refuse": self.should_refuse, "wrongly_refused": self.wrongly_refused,
            "total": self.total,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "refusal_rate": round(self.refusal_rate, 4),
            "thresholds": {
                "precision_min": PRECISION_MIN, "recall_min": RECALL_MIN,
                "refusal_min": REFUSAL_MIN, "refusal_max": REFUSAL_MAX,
            },
            "passed": self.passed,
            "misjudged": self.misjudged,
        }


def case_to_row(case: dict) -> SettlementRow:
    """人工标注 input → SettlementRow（不经过规则，纯结构映射）。"""
    inp = case["input"]
    fees = {name: Decimal(str((inp.get("费用分项") or {}).get(name, 0))) for name in FEE_CATEGORIES}
    diag = inp.get("主诊断") or {}
    facility = inp.get("拟接收机构") or {}
    return SettlementRow(
        list_no=case["case_id"],
        period=inp.get("结算期间", ""),
        dept_name=inp.get("科别", ""),
        main_diagnosis_name=str(diag.get("名称", "")),
        main_diagnosis_code=str(diag.get("代码", "")),
        drg_code=inp.get("病组码", ""),
        total_amount=Decimal(str(inp.get("金额合计", 0))),
        fees=fees,
        admit_date="", discharge_date="", medical_type="", treatment_category="",
        physician="", remark="", source_row_no=0,
        missing_columns=tuple(inp.get("缺列", ())),
        main_diagnosis_count=int(diag.get("计数", 1)),
        main_procedure_count=int(inp.get("主手术计数", 1)),
        diagnosis_source=str(diag.get("来源", "结算清单")),
        discharge_mode=str(inp.get("离院方式", "")),
        receiving_facility_name=str(facility.get("名称", "")),
        receiving_facility_code=str(facility.get("代码", "")),
        group_matchable=bool(inp.get("病组可匹配", True)),
    )


def case_to_meta(case: dict) -> BatchMeta:
    inp = case["input"]
    return BatchMeta(
        period=inp.get("批次期间", ""),
        granularity=inp.get("批次粒度", ""),
        region="gold", source_path="gold/cases.jsonl",
    )


def _pick_verdict(outcomes: Sequence) -> str:
    """取舍优先级：待核实 > 应排除 > 差异 > 一致（待核实先交人工，不拿缺口充差异）。"""
    for v in (VERDICT_PENDING, VERDICT_EXCLUDED, VERDICT_DIFFERENT, VERDICT_CONSISTENT):
        matched = [o for o in outcomes if o.verdict == v and o.triggered]
        if matched:
            return v
    return VERDICT_CONSISTENT


def evaluate_cases(cases: Sequence[dict], rules: Sequence[str] = DEFAULT_RULES) -> MatrixResult:
    """在样例集上跑判定内核并产出混淆矩阵。

    混淆口径：以「可判定-差异」为正类。TP=期望差异且判差异；FP=期望非差异却判差异；
    FN=期望差异却未判差异；TN=期望非差异且判非差异。
    拒判 = 期望或实际落在「待核实」；误拒判 = 期望非拒判却判待核实。
    """
    tp = fp = fn = tn = should_refuse = wrongly_refused = 0
    misjudged: list[dict] = []
    for case in cases:
        row = case_to_row(case)
        meta = case_to_meta(case)
        outcomes = run_rules(row, meta, rules)
        actual = _pick_verdict(outcomes)
        expected = case["expected_verdict"]
        exp_positive = expected == VERDICT_DIFFERENT
        act_positive = actual == VERDICT_DIFFERENT

        if exp_positive and act_positive:
            tp += 1
        elif not exp_positive and act_positive:
            fp += 1
        elif exp_positive and not act_positive:
            fn += 1
        else:
            tn += 1

        exp_refuse = expected == VERDICT_PENDING
        act_refuse = actual == VERDICT_PENDING
        if exp_refuse or act_refuse:
            should_refuse += 1
        if act_refuse and not exp_refuse:
            wrongly_refused += 1

        if actual != expected:
            misjudged.append({
                "case_id": case["case_id"],
                "expected": expected,
                "actual": actual,
                "failed_rules": [o.rule_id for o in outcomes if o.rule_id],
                "reason": next((o.reason for o in outcomes if o.triggered), ""),
            })
    return MatrixResult(tp, fp, fn, tn, should_refuse, wrongly_refused, len(cases), misjudged)


def load_gold(path: str | Path) -> list[dict]:
    p = Path(path)
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def render_markdown(result: MatrixResult) -> str:
    d = result.to_dict()
    lines = [
        "# 金标准混淆矩阵（人工标注 60 例）",
        "",
        "判定口径：以「可判定-差异」为正类；待核实为拒判。",
        "",
        "| 指标 | 实测 | 门槛 | 结论 |",
        "|---|---|---|---|",
        f"| precision | {d['precision']:.4f} | ≥ {PRECISION_MIN:.2f} | {'通过' if d['precision']>=PRECISION_MIN else '不通过'} |",
        f"| recall | {d['recall']:.4f} | ≥ {RECALL_MIN:.2f} | {'通过' if d['recall']>=RECALL_MIN else '不通过'} |",
        f"| 拒判率 | {d['refusal_rate']:.4f} | [{REFUSAL_MIN:.2f}, {REFUSAL_MAX:.2f}] | {'通过' if REFUSAL_MIN<=d['refusal_rate']<=REFUSAL_MAX else '不通过'} |",
        "",
        f"- TP={d['tp']} FP={d['fp']} FN={d['fn']} TN={d['tn']}",
        f"- 应拒判={d['should_refuse']}；误拒判={d['wrongly_refused']}；总样例={d['total']}",
        f"- 总体结论：{'通过' if d['passed'] else '不通过'}",
        "",
        "## 误判清单",
        "",
    ]
    if d["misjudged"]:
        lines.append("| case_id | 期望 | 实际 | 命中规则 | 原因 |")
        lines.append("|---|---|---|---|---|")
        for m in d["misjudged"]:
            lines.append(f"| {m['case_id']} | {m['expected']} | {m['actual']} | "
                         f"{','.join(m['failed_rules'])} | {m['reason'][:60]} |")
    else:
        lines.append("无误判样例。")
    lines.append("")
    lines.append("## 规则依据留痕")
    lines.append("")
    lines.append("- R1 期间对齐：医保办发〔2024〕二（一）")
    lines.append("- R2 依据计数门：国家医保局令第 2 号第三十六条")
    lines.append("- R3 证据来源白名单 / R4 清单硬校验：医保办发〔2021〕34 号 §3-4")
    lines.append("- R5 费用勾稽：医保办发〔2021〕34 号 §1（勾稽式与容差为经验推断）")
    lines.append("- R7 分组口径：医保办发〔2019〕36 号")
    lines.append("- R8 违规分类：国务院令第 735 号第三十八条")
    lines.append("")
    return "\n".join(lines)
