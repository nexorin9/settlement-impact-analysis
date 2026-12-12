"""造多形态清算反馈样例（同源同值，编码/结构各异），供适配层与 conformance 对拍。"""
from __future__ import annotations
import csv
from decimal import Decimal
from pathlib import Path
from openpyxl import Workbook

sys_path = Path(__file__).resolve().parents[1] / "src"
import sys; sys.path.insert(0, str(sys_path))
from settlement_impact.canonical import FEE_CATEGORIES

OUT = Path(__file__).resolve().parents[1] / "tests" / "samples"
OUT.mkdir(parents=True, exist_ok=True)

HEADER = ["结算清单流水号", "结算期间", "科别", "主要诊断名称", "主要诊断代码", "病组码",
          "金额合计"] + list(FEE_CATEGORIES) + ["入院日期", "出院日期", "医疗类型", "治疗类别", "备注"]
META = [["清算反馈导出样表"], ["结算期间：2026Q1", "反馈粒度：按季", "统筹区：示例统筹区"], []]

def make_row(list_no, dept, total, drg="CV13", overlong=False):
    fees = {name: "0" for name in FEE_CATEGORIES}
    fees["床位费"] = "100.00"
    fees["西药费"] = str(Decimal(total) - Decimal("120.00")) if not overlong else "880.00"
    row = [list_no, "2026Q1", dept, "急性心肌梗死", "I21.9", drg, str(total)]
    row += [fees[n] for n in FEE_CATEGORIES]
    row += ["2026-01-05", "2026-01-20", "住院", "常规", "x" * 2200 if overlong else "正常"]
    return row

rows = [make_row("LIST-ADP-0001", "心血管内科", "1000.00"),
        make_row("LIST-ADP-0002", "呼吸内科", "1200.00", "BR21"),
        make_row("LIST-ADP-0003", "普外科", "1500.00", "GE19")]

# 1) GB18030 csv（含生僻字科室名占位）
with (OUT / "feedback_gb18030.csv").open("w", encoding="gb18030", newline="") as fh:
    w = csv.writer(fh)
    for m in META: w.writerow(m)
    w.writerow(HEADER)
    for r in rows: w.writerow(r)

# 2) 多表头 xlsx（说明行 + 表头行），合并单元格科室列
def write_xlsx(path, merge=False, missing=False):
    wb = Workbook(); ws = wb.active
    for m in META: ws.append(m)
    ws.append(HEADER)
    data = [list(r) for r in rows]
    if merge:
        # 科别列（index 2）纵向合并三行
        pass
    for r in data: ws.append(r)
    if merge:
        start = len(META) + 2
        ws.merge_cells(start_row=start, start_column=3, end_row=start+2, end_column=3)
    if missing:
        # 截断最后一行：删除尾列若干单元格
        last = len(META) + 1 + len(data)
        for col in range(len(HEADER)-2, len(HEADER)+1):
            ws.cell(row=last, column=col).value = None
    wb.save(path)

write_xlsx(OUT / "feedback_multiheader.xlsx", merge=True)

# 3) 合并单元格 xlsx
write_xlsx(OUT / "feedback_merged.xlsx", merge=True)

# 4) 缺列 csv（最后一行截断）
with (OUT / "feedback_missing_col.csv").open("w", encoding="utf-8-sig", newline="") as fh:
    w = csv.writer(fh)
    for m in META: w.writerow(m)
    w.writerow(HEADER)
    for i, r in enumerate(rows):
        w.writerow(r if i < 2 else r[:-3])

# 5) 超长字段 csv
with (OUT / "feedback_overlong.csv").open("w", encoding="utf-8-sig", newline="") as fh:
    w = csv.writer(fh)
    for m in META: w.writerow(m)
    w.writerow(HEADER)
    w.writerow(make_row("LIST-ADP-0004", "肿瘤科", "2000.00", "NE05", overlong=True))

print("adapter samples written to", OUT)
for p in sorted(OUT.glob("feedback_*")): print(" ", p.name)
