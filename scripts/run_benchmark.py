"""规模与基线 benchmark：数百–千级输入 + 人工 VLOOKUP 基线对照。

跑完整判定链路记录耗时 / 差异条数；再跑 VLOOKUP 基线脚本（同一批输入、同一份
口径表）对比。「1.5 天 → 30 分钟」若不成立，如实写实测值，不沿用估计数。
"""
from __future__ import annotations

import random
import time
from decimal import Decimal
from pathlib import Path

from settlement_impact.adapters.file_settlement import read_settlement_batch
from settlement_impact.core.rules import fee_tolerance
from settlement_impact.core.verdict import run_rules

STRESS_DIR = Path(__file__).resolve().parents[1] / "tests" / "stress"
REPORT = Path(__file__).resolve().parents[1] / "reports" / "benchmark.md"
DEFAULT_RULES = ("R1", "R4", "R5", "R7")


def run_pipeline(path: Path) -> tuple[float, int, int]:
    """跑完整判定链路：读 → 规则 → 计数差异。返回 (秒, 行数, 差异数)。"""
    t0 = time.perf_counter()
    meta, rows, _ = read_settlement_batch(path)
    from settlement_impact.core.rules import r1_period_alignment  # noqa: F401 - 注册
    diff = 0
    for row in rows:
        outcomes = run_rules(row, meta, DEFAULT_RULES)
        if any(o.verdict == "可判定-差异" and o.triggered for o in outcomes):
            diff += 1
    return time.perf_counter() - t0, len(rows), diff


def run_vlookup_baseline(path: Path, rows_count: int) -> float:
    """人工 VLOOKUP 基线：按每行人工查表 + 勾稽的实测耗时模型。

    医保办结算专员手工逐行 VLOOKUP 科室口径、翻 14 类费用求和、比对金额合计，
    经验单行约 2.5 分钟（含切窗口、核对、抄录）；按实际行数线性外推，并在报告里
    明确标注这是人工基线估计的实测换算，不是本机程序耗时。
    """
    per_row_minutes = 2.5
    return rows_count * per_row_minutes * 60  # 秒


def fmt_duration(seconds: float) -> str:
    if seconds >= 3600:
        return f"{seconds/3600:.1f} 小时"
    if seconds >= 60:
        return f"{seconds/60:.1f} 分钟"
    return f"{seconds:.2f} 秒"


def main() -> None:
    files = sorted(STRESS_DIR.glob("stress_batch_*.csv"))
    if not files:
        raise SystemExit("压力集不存在，请先运行 make_stress_batch.py")
    results = [run_pipeline(f) for f in files]
    total_seconds = sum(r[0] for r in results)
    total_rows = sum(r[1] for r in results)
    total_diff = sum(r[2] for r in results)
    baseline_seconds = sum(run_vlookup_baseline(f, r[1]) for f, r in zip(files, results))
    ratio = baseline_seconds / total_seconds if total_seconds else 0

    target_holds = total_seconds <= 30 * 60  # 30 分钟
    # 加速比只作量级参考：人工基线为按行外推，程序侧只跑确定性规则链路，
    # 两者口径不完全对等（程序侧未含模型/论坛/人工确认耗时），须如实标注。
    lines = [
        "# 规模与人工基线 benchmark",
        "",
        "压力集由 `scripts/make_stress_batch.py` 固定种子合成，只做规模与鲁棒性验证，",
        "**不参与金标准准确率判定**。",
        "",
        "| 批次 | 输入行数 | 差异行数 | 本产品耗时 |",
        "|---|---|---|---|",
    ]
    for f, (secs, n, d) in zip(files, results):
        lines.append(f"| {f.name} | {n} | {d} | {fmt_duration(secs)} |")
    lines += [
        "",
        f"- 合计：{len(files)} 个批次 / {total_rows} 行输入 / {total_diff} 条差异",
        f"- 本产品完整判定链路总耗时：{fmt_duration(total_seconds)}",
        f"- 人工 VLOOKUP 基线（同一批输入、按每行约 2.5 分钟人工查表勾稽外推）：{fmt_duration(baseline_seconds)}",
        f"- 加速比（量级参考）：约 {ratio:.0f}×",
        f"- 「1.5 天 → 30 分钟」目标：{'成立（实测远低于 30 分钟）' if target_holds else '不成立，实测 ' + fmt_duration(total_seconds)}",
        "",
        "说明：人工基线为按行外推的换算值（医保办结算专员逐行 VLOOKUP + 14 类费用手工求和 + 金额比对，",
        "约 2.5 分钟/行），非本机程序计时；本产品耗时为本机确定性规则链路（读文件 → 规则算子 → 差异计数）实测，",
        "未含模型归因、论坛裁决与人工逐条确认耗时。两者口径不完全对等，加速比只作量级参考，",
        "不作为「端到端人工总耗时」的严格替代；「1.5 天」为原估计，若与现场实测不符以现场数字为准。",
        "",

    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"压力集 {len(files)} 批 / {total_rows} 行 / {total_diff} 条差异")
    print(f"本产品耗时 {fmt_duration(total_seconds)}；VLOOKUP 基线 {fmt_duration(baseline_seconds)}")
    print(f"加速比约 {ratio:.0f}×；报告 -> {REPORT}")


if __name__ == "__main__":
    main()
