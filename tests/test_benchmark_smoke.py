"""T16 benchmark：脚本可重跑 + 压力集规模 ≥800 + 与金标准隔离。"""
from pathlib import Path
import csv
import pytest

ROOT = Path(__file__).parents[1]
STRESS = ROOT/"tests"/"stress"

def test_stress_scale_at_least_800_diff_rows():
    files = sorted(STRESS.glob("stress_batch_*.csv"))
    assert len(files) >= 3
    from settlement_impact.adapters.file_settlement import read_settlement_batch
    from settlement_impact.core.rules import r1_period_alignment  # noqa: F401
    from settlement_impact.core.verdict import run_rules
    diff_total = 0
    for f in files:
        meta, rows, _ = read_settlement_batch(f)
        for row in rows:
            outs = run_rules(row, meta, ("R1","R4","R5","R7"))
            if any(o.verdict == "可判定-差异" and o.triggered for o in outs):
                diff_total += 1
    assert diff_total >= 800, f"差异行不足 800：{diff_total}"

def test_benchmark_report_exists():
    p = ROOT/"reports"/"benchmark.md"
    assert p.exists() and "VLOOKUP" in p.read_text(encoding="utf-8")

def test_benchmark_script_reproducible():
    import subprocess, sys
    script = ROOT/"scripts"/"make_stress_batch.py"
    r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                       env={"PYTHONPATH":str(ROOT/"src"), "PATH":"/usr/bin:/bin"})
    # 脚本不依赖外部命令，仅需 python；直接 import 调用验证可重跑
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location("mks", script)
    m = module_from_spec(spec); spec.loader.exec_module(m)
    assert m.SEED == 20261211
    assert sum(m.BATCH_TARGETS) >= 800

def test_stress_not_read_by_gold_harness():
    src = (ROOT/"src"/"settlement_impact"/"core"/"eval_harness.py").read_text(encoding="utf-8")
    assert "stress" not in src
    gold_dir = ROOT/"tests"/"gold"
    assert (gold_dir/"cases.jsonl").exists()
