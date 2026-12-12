"""T23 混淆矩阵：三数落盘 + 门槛判定逻辑。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from settlement_impact.core.eval_harness import (
    PRECISION_MIN, RECALL_MIN, REFUSAL_MIN, REFUSAL_MAX,
    MatrixResult, evaluate_cases, load_gold, render_markdown,
)

ROOT = Path(__file__).parents[1]


def test_matrix_reports_exist():
    assert (ROOT / "reports" / "gold-matrix.json").exists()
    assert (ROOT / "reports" / "gold-matrix.md").exists()


def test_matrix_json_has_three_numbers_and_thresholds():
    d = json.loads((ROOT / "reports" / "gold-matrix.json").read_text(encoding="utf-8"))
    for key in ("precision", "recall", "refusal_rate", "thresholds", "passed", "misjudged"):
        assert key in d
    assert d["thresholds"]["precision_min"] == PRECISION_MIN
    assert d["thresholds"]["refusal_min"] == REFUSAL_MIN


def test_evaluate_cases_meets_thresholds():
    r = evaluate_cases(load_gold(ROOT / "tests" / "gold" / "cases.jsonl"))
    assert r.precision >= PRECISION_MIN, r.precision
    assert r.recall >= RECALL_MIN, r.recall
    assert REFUSAL_MIN <= r.refusal_rate <= REFUSAL_MAX, r.refusal_rate
    assert r.passed


def test_threshold_logic_rejects_low_precision():
    r = MatrixResult(tp=8, fp=3, fn=1, tn=48, should_refuse=15, wrongly_refused=0,
                     total=60, misjudged=[])
    assert r.precision < PRECISION_MIN
    assert not r.passed  # precision 不达标即不通过，不放宽门槛换通过


def test_threshold_logic_rejects_out_of_range_refusal():
    r = MatrixResult(tp=30, fp=0, fn=0, tn=30, should_refuse=3, wrongly_refused=0,
                     total=60, misjudged=[])
    assert r.refusal_rate < REFUSAL_MIN
    assert not r.passed


def test_markdown_has_three_numbers_and_misjudge_section():
    md = render_markdown(evaluate_cases(load_gold(ROOT / "tests" / "gold" / "cases.jsonl")))
    assert "precision" in md and "recall" in md and "拒判率" in md
    assert "误判清单" in md
