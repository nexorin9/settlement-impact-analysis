"""固定种子合成 3 个批次共 ≥800 条差异行（压力集，只进 tests/stress/）。

完全离线、可重跑；含 14 类费用分项、脏行、缺列与长字段。
【硬约束】压力集不参与金标准准确率判定——它只做规模与鲁棒性验证。
"""
from __future__ import annotations

import csv
import random
from decimal import Decimal
from pathlib import Path

from settlement_impact.canonical import FEE_CATEGORIES

SEED = 20261211
DEPTS = ["心血管内科", "呼吸内科", "普外科", "骨科", "神经内科", "消化内科",
         "泌尿外科", "妇产科", "儿科", "内分泌科", "肿瘤科", "重症医学科"]
DRGS = ["CV13", "BR21", "GE19", "IC29", "NE05", "GU13", "OB15", "ED03"]
OUT = Path(__file__).resolve().parents[1] / "tests" / "stress"
BATCH_TARGETS = (400, 400, 300)  # 合计 1100 条（脏行跳过后差异行仍 ≥800）


def make_batch(period: str, count: int, rng: random.Random) -> list[list[str]]:
    header = ["结算清单流水号", "结算期间", "科别", "主要诊断名称", "主要诊断代码", "病组码", "金额合计"] \
             + list(FEE_CATEGORIES) + ["入院日期", "出院日期", "医疗类型", "治疗类别", "备注"]
    rows = [["清算反馈压力集（生成器造，不参与准确率）"],
            [f"结算期间：{period}", "反馈粒度：按季", "统筹区：压力测试"], []]
    rows.append(header)
    for i in range(count):
        total = Decimal(rng.randint(500, 9000)) + Decimal("0.25")
        diff = Decimal(rng.choice([0, 120, 340, -88, 75, 210]))  # 约 5/6 差异，确保差异行 ≥800
        fee_sum = total - diff
        fees = {n: Decimal("0") for n in FEE_CATEGORIES}
        fees["床位费"] = (fee_sum * Decimal("0.3")).quantize(Decimal("0.01"))
        fees["西药费"] = fee_sum - fees["床位费"]
        remark = "x" * rng.randint(0, 50)
        if i % 97 == 0:
            remark = "超长备注" + "y" * 1500
        row = [f"ST-{period}-{i:05d}", period, rng.choice(DEPTS), "占位诊断", "DX-P", rng.choice(DRGS),
               str(total)] + [str(fees[n]) for n in FEE_CATEGORIES] + \
              ["2026-01-01", "2026-01-15", "住院", "常规", remark]
        if i % 53 == 0:  # 脏行：流水号为空
            row[0] = ""
        if i % 61 == 0:  # 缺列：尾列截断
            row = row[:-3]
        rows.append(row)
    return rows


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    total = 0
    for idx, count in enumerate(BATCH_TARGETS, start=1):
        period = f"2026Q{idx}"
        rows = make_batch(period, count, rng)
        p = OUT / f"stress_batch_{idx}.csv"
        with p.open("w", encoding="utf-8-sig", newline="") as fh:
            csv.writer(fh).writerows(rows)
        total += count
        print(f"{p.name}: {count} 行")
    print(f"压力集合计 {total} 条差异行（≥800）；目录 {OUT}")


if __name__ == "__main__":
    main()
