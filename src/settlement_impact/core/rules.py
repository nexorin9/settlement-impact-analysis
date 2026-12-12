"""规则算子：R1 期间对齐、R5 费用勾稽。

每个算子都是纯函数：输入一行清算反馈 + 批次元数据，输出可判定的结论与依据。
算子带 basis（文件 + 文号 + 条款 + 原文摘录），无依据不得出结论。
"""
from __future__ import annotations

import os
import re
from decimal import Decimal

from ..canonical import FEE_CATEGORIES, Basis, BatchMeta, SettlementRow
from ..dictionaries.policy_seed import basis_for
from .verdict import (
    VERDICT_CONSISTENT,
    VERDICT_DIFFERENT,
    VERDICT_EXCLUDED,
    VERDICT_PENDING,
    RuleOutcome,
    register_rule,
)

# R5 的勾稽式与容差为经验推断，待目标统筹区清单版本补齐后确认
R5_INFERRED_GAP = "勾稽式与容差为经验推断，待目标统筹区执行的清单版本确认后复核"

_QUARTER_RE = re.compile(r"^\d{4}\s*[Qq季第]?([1-4])\s*季?$")
_MONTH_RE = re.compile(r"^\d{4}[-/年]?(0[1-9]|1[0-2])\s*月?$")


def period_granularity(period: str) -> str:
    """由期间值推断反馈粒度：2026Q1 → 按季；2026-04 / 202604 → 按月。"""
    value = (period or "").strip()
    if _QUARTER_RE.match(value.replace("第", "").replace("季", "Q")) or re.match(r"^\d{4}Q[1-4]$", value, re.IGNORECASE):
        return "按季"
    if _MONTH_RE.match(value):
        return "按月"
    return "未知"


def fee_tolerance() -> Decimal:
    """勾稽容差（默认 0.01 元）；只从环境变量读，无硬编码阈值。"""
    raw = os.environ.get("FEE_RECONCILE_TOLERANCE", "0.01").strip() or "0.01"
    try:
        return Decimal(raw)
    except Exception:
        return Decimal("0.01")


@register_rule("R1")
def r1_period_alignment(row: SettlementRow, meta: BatchMeta) -> RuleOutcome:
    """R1 清算反馈按月/按季反馈：期间键与反馈粒度必须与批次元数据一致。"""
    basis = basis_for("R1")
    if not row.period:
        return RuleOutcome(
            True, VERDICT_PENDING, basis,
            "结算期间缺失，无法与批次元数据对齐", ("期间键缺失",),
        )
    if row.period != meta.period:
        return RuleOutcome(
            True, VERDICT_PENDING, basis,
            f"行结算期间「{row.period}」与批次元数据结算期间「{meta.period}」不一致",
            ("期间键与批次不一致",),
        )
    granularity = period_granularity(row.period)
    if granularity != meta.granularity:
        return RuleOutcome(
            True, VERDICT_PENDING, basis,
            f"行结算期间粒度「{granularity}」与批次反馈粒度「{meta.granularity}」不一致",
            ("期间粒度与批次不一致",),
        )
    return RuleOutcome(
        False, VERDICT_CONSISTENT, basis,
        f"结算期间「{row.period}」与批次反馈粒度「{meta.granularity}」一致",
    )


@register_rule("R5")
def r5_fee_reconciliation(row: SettlementRow, meta: BatchMeta) -> RuleOutcome:
    """R5 费用构成：金额合计与 14 类费用求和的勾稽。"""
    basis = basis_for("R5", basis_status="inferred")
    if row.missing_columns:
        missing = "、".join(row.missing_columns)
        return RuleOutcome(
            True, VERDICT_PENDING, basis,
            f"费用分项列缺失（{missing}），金额合计与 14 类费用无法勾稽",
            ("费用分项缺列，勾稽不可判",),
            basis_note=R5_INFERRED_GAP,
        )
    fee_sum = sum((row.fees.get(name, Decimal("0")) for name in FEE_CATEGORIES), Decimal("0"))
    diff = row.total_amount - fee_sum
    tolerance = fee_tolerance()
    if abs(diff) > tolerance:
        return RuleOutcome(
            True, VERDICT_DIFFERENT, basis,
            f"金额合计 {row.total_amount} 与 14 类费用之和 {fee_sum} 相差 {diff} 元，超出容差 {tolerance} 元",
            (),
            basis_note=R5_INFERRED_GAP,
        )
    return RuleOutcome(
        False, VERDICT_CONSISTENT, basis,
        f"14 类费用之和 {fee_sum} 与金额合计 {row.total_amount} 一致（容差 {tolerance} 元）",
        (),
        basis_note=R5_INFERRED_GAP,
    )


# ---------------------------------------------------------------------------
# R3 / R4 / R6 / R7 / R8 —— 判定内核②与规则框架补充（任务 8 / 20）
# ---------------------------------------------------------------------------

# R3 证据来源白名单：主诊断类证据只允许取自结算清单
_EVIDENCE_WHITELIST = ("结算清单", "医保结算清单", "清单")


@register_rule("R3")
def r3_evidence_source_whitelist(row: SettlementRow, meta: BatchMeta) -> RuleOutcome:
    """R3 主诊断类证据来源白名单（清单字段规范 §4）。

    来源不符（如取病案首页主诊断校验清单主诊断）→ 降级为不可判定（待核实）。
    """
    basis = basis_for("R3")
    source = (getattr(row, "diagnosis_source", "") or "").strip()
    if source and source not in _EVIDENCE_WHITELIST:
        return RuleOutcome(
            True, VERDICT_PENDING, basis,
            f"主诊断证据来源「{source}」不在白名单（仅允许结算清单），降级为不可判定",
            ("证据来源不符",),
        )
    return RuleOutcome(False, VERDICT_CONSISTENT, basis, "主诊断证据来源符合白名单（结算清单）")


@register_rule("R4")
def r4_list_hardcheck(row: SettlementRow, meta: BatchMeta) -> RuleOutcome:
    """R4 清单硬校验集合算子：主诊断唯一 / 主手术唯一 / 离院方式联动。"""
    basis = basis_for("R4")
    failures: list[str] = []
    if getattr(row, "main_diagnosis_count", 1) != 1:
        failures.append(f"主诊断计数={row.main_diagnosis_count}（应为 1）")
    if getattr(row, "main_procedure_count", 1) > 1:
        failures.append(f"主手术操作计数={row.main_procedure_count}（应≤1）")
    discharge = (getattr(row, "discharge_mode", "") or "").strip()
    if discharge in ("2", "3"):
        if not (getattr(row, "receiving_facility_name", "") or "").strip() or \
           not (getattr(row, "receiving_facility_code", "") or "").strip():
            failures.append(f"离院方式={discharge}（转院/转社区）但拟接收机构名称或代码为空")
    if failures:
        return RuleOutcome(
            True, VERDICT_EXCLUDED, basis,
            "清单质控硬校验不通过：" + "；".join(failures),
            tuple(failures),
        )
    return RuleOutcome(False, VERDICT_CONSISTENT, basis, "清单质控硬校验通过")


@register_rule("R6")
def r6_output_guard(row: SettlementRow, meta: BatchMeta) -> RuleOutcome:
    """R6 输出侧护栏：判定结果不得携带考核扣款 / 绩效挂钩 / 处罚建议字段。

    本算子做规则级前置校验；载荷级白名单在 payload_guard 任务落地。
    """
    basis = basis_for("R6")
    raw = row.raw or {}
    banned = ("考核扣款", "绩效挂钩", "处罚建议", "扣款建议", "绩效分配")
    hits = [k for k in raw if any(w in k for w in banned)]
    if hits:
        return RuleOutcome(
            True, VERDICT_EXCLUDED, basis,
            "判定依据载荷含禁用字段：" + "、".join(hits) + "（医保办发〔2024〕二（一）：不得与考核绩效挂钩）",
            ("载荷护栏命中",),
        )
    return RuleOutcome(False, VERDICT_CONSISTENT, basis, "载荷未命中 R6 禁用字段")


@register_rule("R7")
def r7_grouping_path(row: SettlementRow, meta: BatchMeta) -> RuleOutcome:
    """R7 分组口径参照：病组码 → MDC / ADRG 类与类型（医保办发〔2019〕36 号）。

    明细粒度不足时只到 ADRG 类/类型，显式标注粒度上限；无法匹配 → 待核实，不硬判。
    """
    basis = basis_for("R7")
    if not getattr(row, "group_matchable", True):
        return RuleOutcome(
            True, VERDICT_PENDING, basis,
            f"病组码「{row.drg_code}」在分组基准中无法匹配路径，标待核实（不硬判）",
            ("分组路径无法匹配",),
        )
    if not row.drg_code:
        return RuleOutcome(
            True, VERDICT_PENDING, basis, "病组码为空，无法匹配分组路径", ("病组码缺失",),
        )
    return RuleOutcome(
        False, VERDICT_CONSISTENT, basis,
        f"病组码「{row.drg_code}」可匹配分组路径（粒度上限：ADRG 类/类型，明细未收录）",
    )


@register_rule("R8")
def r8_violation_classify(row: SettlementRow, meta: BatchMeta) -> RuleOutcome:
    """R8 违规类差异分类：只输出分类与依据，绝不输出违规认定结论（人工复核门）。"""
    basis = basis_for("R8")
    remark = (row.remark or "") + " " + " ".join(str(v) for v in (row.raw or {}).values())
    categories = []
    if "重复收费" in remark:
        categories.append("重复收费")
    if "分解住院" in remark or "再入院" in remark:
        categories.append("分解住院")
    if "串换" in remark:
        categories.append("串换项目")
    if not categories:
        return RuleOutcome(False, VERDICT_CONSISTENT, basis, "未命中违规类差异分类特征")
    return RuleOutcome(
        True, VERDICT_CONSISTENT, basis,
        "命中违规类差异分类特征：" + "、".join(categories) + "（仅分类，须人工复核，不作违规认定）",
    )
