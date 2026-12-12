"""命令行入口：清算差异归因分析。

    python -m settlement_impact.cli analyze \
        --input tests/samples/settlement_feedback_sample.xlsx \
        --cost  tests/samples/cost_side_hrp_export.csv \
        --out   out/verdicts.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analysis import DEFAULT_RULES, analyze_batch
from .core.rules import fee_tolerance
from .export import write_verdicts_csv


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="settlement-impact",
        description="医保清算科室影响分析系统 —— 清算反馈差异归因与依据锚点装配",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="读一个清算反馈批次，产出带依据锚点的差异清单")
    analyze.add_argument("--input", required=True, help="清算反馈文件（.xlsx 或 .csv）")
    analyze.add_argument("--cost", default=None, help="院内成本侧导出文件（可选；未接时相关差异标待核实）")
    analyze.add_argument("--out", default="out/verdicts.csv", help="差异清单 CSV 输出路径")
    analyze.add_argument(
        "--rules",
        default=",".join(DEFAULT_RULES),
        help="启用的规则算子，逗号分隔（默认 R1,R5）",
    )
    analyze.add_argument(
        "--dimension",
        default="科室×期间",
        help="探查维度（科室×期间 / 病组×收费项目 / 期间边界 / 全量逐行）",
    )
    analyze.add_argument("--quiet", action="store_true", help="只输出产物路径")
    return parser


def _run_analyze(args: argparse.Namespace) -> int:
    rules = tuple(r.strip() for r in args.rules.split(",") if r.strip())
    result = analyze_batch(
        input_path=args.input,
        cost_path=args.cost,
        rules=rules,
        probe_spec={
            "dimension": args.dimension,
            "filters": (),
            "target": "清算反馈文件",
            "expected_output": "逐行勾稽差异清单",
        },
    )
    out_path = write_verdicts_csv(result, args.out)

    if args.quiet:
        print(out_path)
        return 0

    meta = result.meta
    print(f"批次：{Path(meta.source_path).name}")
    print(f"  结算期间 {meta.period}｜反馈粒度 {meta.granularity}｜统筹区 {meta.region}")
    print(f"  编码 {meta.encoding}｜表头第 {meta.header_row_no} 行｜读入 {meta.total_rows} 行")
    print(f"  探查：{result.probe.plan.describe()}")
    if result.probe.note:
        print(f"  降级：{result.probe.note}")
    if result.probe.buckets:
        print(f"  分桶盘点：{result.probe.bucket_summary()}")

    print(f"判定计数：")
    for verdict, count in sorted(result.counts().items()):
        print(f"  {verdict}：{count} 条")

    dec = [f for f in result.findings if f.verdict.verdict == "可判定-差异"]
    for finding in dec[:3]:
        anchors = "｜".join(f"{a.label}·{a.locator}" for a in finding.verdict.anchors)
        print(f"  差异：{finding.row.dept_name} {finding.row.list_no} 勾稽差额 {finding.fee_diff}｜依据 {anchors}")

    pending = [f for f in result.findings if f.verdict.verdict == "待核实"]
    for finding in pending[:3]:
        print(f"  待核实：{finding.row.dept_name} {finding.row.list_no} —— {finding.verdict.reason}")

    if result.issues:
        print("问题码统计：")
        for code, count in sorted(result.issue_counts().items()):
            print(f"  {code}：{count} 条")

    print(f"容差：{fee_tolerance()} 元")
    print(f"差异清单：{out_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "analyze":
        return _run_analyze(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
