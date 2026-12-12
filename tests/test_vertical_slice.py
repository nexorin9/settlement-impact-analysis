"""端到端竖切测试：真实形态清算反馈 → 带三处依据锚点的判定 → 落盘清单。

对应验收口径：
  一条命令可复现；out/verdicts.csv 至少含 1 行带原文锚点的判定；
  首条差异同时绑定结算清单原始行 / 院内成本表对应行 / 制度条款原文（含文号）三处锚点。
"""
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
SAMPLES = PROJECT_ROOT / "tests" / "samples"
XLSX_SAMPLE = SAMPLES / "settlement_feedback_sample.xlsx"
CSV_SAMPLE = SAMPLES / "settlement_feedback_sample.csv"
COST_SAMPLE = SAMPLES / "cost_side_hrp_export.csv"

sys.path.insert(0, str(SRC))

from settlement_impact.analysis import analyze_batch  # noqa: E402
from settlement_impact.export import EXPORT_COLUMNS, write_verdicts_csv  # noqa: E402


def _run_cli(out_path: Path, sample: Path = XLSX_SAMPLE) -> subprocess.CompletedProcess:
    """跑一次分析命令（与 README 快速开始一致）。"""
    return subprocess.run(
        [
            sys.executable, "-m", "settlement_impact.cli", "analyze",
            "--input", str(sample),
            "--cost", str(COST_SAMPLE),
            "--out", str(out_path),
        ],
        cwd=PROJECT_ROOT,
        env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="module")
def result():
    return analyze_batch(XLSX_SAMPLE, COST_SAMPLE)


def test_cli_runs_and_writes_verdicts_csv(tmp_path: Path) -> None:
    """一条命令可复现：分析跑通且清单落盘。"""
    out_path = tmp_path / "verdicts.csv"
    proc = _run_cli(out_path)
    assert proc.returncode == 0, proc.stderr
    assert out_path.exists(), "差异清单未落盘"
    rows = list(csv.DictReader(out_path.open(encoding="utf-8-sig")))
    assert len(rows) >= 1, "差异清单为空"


def test_csv_has_expected_columns_and_anchors(tmp_path: Path) -> None:
    """清单列序固定，且每行都带可点回行号的依据摘要。"""
    out_path = tmp_path / "verdicts.csv"
    _run_cli(out_path)
    with out_path.open(encoding="utf-8-sig") as fh:
        reader = csv.reader(fh)
        header = next(reader)
    assert tuple(header) == EXPORT_COLUMNS
    rows = list(csv.DictReader(out_path.open(encoding="utf-8-sig")))
    for row in rows:
        assert row["依据摘要"], f"{row['结算清单流水号']} 缺依据摘要"
        assert "第" in row["依据摘要"], f"{row['结算清单流水号']} 依据摘要未带行号"
        assert row["依据文号"], f"{row['结算清单流水号']} 缺依据文号"
        assert row["依据条款"], f"{row['结算清单流水号']} 缺依据条款"
        assert row["依据原文"], f"{row['结算清单流水号']} 缺依据原文"


def test_first_difference_carries_three_evidence_anchors(result) -> None:
    """首条差异必须同时绑定三处锚点：清单原始行 / 成本表对应行 / 制度条款原文。"""
    diffs = [f for f in result.findings if f.verdict.verdict == "可判定-差异"]
    assert diffs, "未产出任何可判定差异"
    first = diffs[0]
    assert first.row.list_no == "LIST-EXAMPLE-0002"
    assert first.fee_diff == pytest.approx(-120)

    kinds = [a.kind for a in first.verdict.anchors]
    assert kinds == ["settlement_row", "cost_row", "policy_clause"]

    settlement, cost, policy = first.verdict.anchors
    assert settlement.locator == "第6行"
    assert "金额合计" in settlement.excerpt and "床位费" in settlement.excerpt
    assert cost.locator.startswith("第")
    assert "凭证=" in cost.excerpt
    assert policy.source_ref.startswith("医保办发〔2021〕34号")
    assert "14 类费用" in policy.excerpt


def test_basis_gate_and_gap_marking(result) -> None:
    """缺列行与期间不符行一律判待核实，缺锚点要写进缺口说明。"""
    pending = {f.row.list_no: f for f in result.findings if f.verdict.verdict == "待核实"}

    truncated = pending.get("LIST-EXAMPLE-0005")
    assert truncated is not None, "被截断的行应判待核实"
    assert "费用分项缺列" in "；".join(truncated.verdict.gaps)

    period_mismatch = pending.get("LIST-EXAMPLE-0004")
    assert period_mismatch is not None, "期间与批次反馈粒度不符的行应判待核实"
    assert "期间键与批次不一致" in "；".join(period_mismatch.verdict.gaps)

    # 院内成本侧无对应数据时，缺口说明里必须写明缺哪一处锚点
    no_cost = [f for f in result.findings if f.row.dept_name == "肿瘤内科"]
    assert no_cost and "缺院内成本表对应行" in "；".join(no_cost[0].verdict.gaps)


def test_dirty_row_skipped_with_row_number(result) -> None:
    """脏行跳过但留行号，不静默丢行。"""
    codes = {issue.code for issue in result.issues}
    assert "DIRTY_ROW_SKIPPED" in codes
    dirty = [i for i in result.issues if i.code == "DIRTY_ROW_SKIPPED"]
    assert dirty[0].row_no == 10, "脏行未记录原始行号"


def test_missing_column_issue_carries_row_number(result) -> None:
    """缺列要有错码与行号。"""
    missing = [i for i in result.issues if i.code == "MISSING_COLUMN"]
    assert missing, "未记录缺列"
    assert missing[0].row_no == 9, "缺列未记录原始行号"


def test_xlsx_and_csv_variants_agree(tmp_path: Path) -> None:
    """同一份数据两种投放形态（xlsx 合并单元格 / GB18030 csv）判定必须一致。"""
    from_xlsx = analyze_batch(XLSX_SAMPLE, COST_SAMPLE)
    from_csv = analyze_batch(CSV_SAMPLE, COST_SAMPLE)
    assert len(from_xlsx.findings) == len(from_csv.findings)
    for left, right in zip(from_xlsx.findings, from_csv.findings):
        assert left.row.list_no == right.row.list_no
        assert left.verdict.verdict == right.verdict.verdict
        assert left.fee_diff == right.fee_diff
        assert left.cost_diff == right.cost_diff
        assert [a.kind for a in left.verdict.anchors] == [a.kind for a in right.verdict.anchors]
    assert from_csv.meta.encoding == "gb18030", "未按 GB18030 解码 CSV"


def test_export_is_byte_stable(tmp_path: Path) -> None:
    """同一输入两次导出字节一致（下游表格不会对不上）。"""
    first = write_verdicts_csv(analyze_batch(XLSX_SAMPLE, COST_SAMPLE), tmp_path / "a.csv")
    second = write_verdicts_csv(analyze_batch(XLSX_SAMPLE, COST_SAMPLE), tmp_path / "b.csv")
    assert first.read_bytes() == second.read_bytes()
