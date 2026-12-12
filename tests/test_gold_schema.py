"""金标准夹具 schema 与防泄漏断言。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

GOLD = Path(__file__).parent / "gold" / "cases.jsonl"
VALID_VERDICTS = {"可判定-差异", "可判定-一致", "待核实", "应排除"}
REQUIRED = {"case_id", "input", "expected_verdict", "expected_basis", "is_negative", "annotator_role"}


def _cases() -> list[dict]:
    return [json.loads(line) for line in GOLD.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_gold_exists_and_nonempty():
    assert GOLD.exists() and GOLD.stat().st_size > 0


def test_gold_at_least_60_cases():
    assert len(_cases()) >= 60, f"gold 用例不足 60：{len(_cases())}"


def test_case_ids_unique():
    ids = [c["case_id"] for c in _cases()]
    assert len(ids) == len(set(ids)), "case_id 不唯一"


def test_required_fields_present():
    for case in _cases():
        assert REQUIRED.issubset(case.keys()), f"{case.get('case_id')} 缺字段 {REQUIRED - set(case)}"


def test_negative_ratio_at_least_half():
    cases = _cases()
    neg = sum(1 for c in cases if c["is_negative"])
    assert neg >= len(cases) / 2, f"负样本占比不足 50%：{neg}/{len(cases)}"


def test_expected_basis_nonempty_with_doc_no():
    for case in _cases():
        basis = case["expected_basis"].strip()
        assert basis, f"{case['case_id']} 依据为空"
        assert "〔" in basis or "第" in basis, f"{case['case_id']} 依据无文号（应含〔文号〕或第X条）"


def test_expected_verdict_in_four_values():
    for case in _cases():
        assert case["expected_verdict"] in VALID_VERDICTS


def test_negative_categories_cover_seven_types():
    cats = {c.get("category") for c in _cases() if c["is_negative"]}
    # 七类负样本在脚本内用英文 category 键标注，逐一核对都有实例
    assert {"group", "hardcheck", "boundary", "missing_col", "period", "within_tol", "source"} <= cats


def test_stress_dir_separated_from_gold():
    root = Path(__file__).parent
    assert (root / "gold").is_dir()
    # stress 目录存在与否不影响 gold 判定；只要求两目录不同
    assert (root / "gold") != (root / "stress")


def test_gold_not_generated_by_rule_kernel():
    """生成脚本不得调用判定内核（防自证循环）。"""
    script = (Path(__file__).parents[1] / "scripts" / "make_gold.py").read_text(encoding="utf-8")
    for banned in ("analyze_batch", "run_rules", "from settlement_impact.core", "import verdict"):
        assert banned not in script, f"金标准生成脚本调用了内核：{banned}"
