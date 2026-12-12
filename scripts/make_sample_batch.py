#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「真实形态」样例批次。

产物（全部落 tests/samples/，仅作测试数据层，不是最终对接方式）：
  settlement_feedback_sample.xlsx  清算反馈导出：多表头 / 合并单元格 / 脏行 / 缺列截断 / 超长字段
  settlement_feedback_sample.csv   同源 CSV，GB18030 编码
  cost_side_hrp_export.csv         院内成本侧（HRP 只读视图的导出快照），UTF-8

样例中的标识一律用占位符（LIST-EXAMPLE-* / VOUCHER-EXAMPLE-*），不含任何可识别到真实患者的字段。
脚本可重跑且完全离线，输出确定。
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLES = PROJECT_ROOT / "tests" / "samples"

# 14 类费用（《医疗保障基金结算清单填写规范》· 医疗收费信息分区）
FEE_COLUMNS = [
    "床位费", "诊察费", "检查费", "化验费", "治疗费", "手术费", "护理费",
    "卫生材料费", "西药费", "中药饮片费", "中成药费", "一般诊疗费", "挂号费", "其他费",
]

COLUMNS = [
    "序号", "结算清单流水号", "结算期间", "科别", "主要诊断名称", "主要诊断代码", "病组码",
    "金额合计", *FEE_COLUMNS,
    "入院日期", "出院日期", "医疗类型", "治疗类别", "主管医师", "备注",
]

BATCH_TITLE = "医疗保障基金结算清单反馈表（脱敏样例 · 用途：院内清算差异归因演练）"
BATCH_META_LINE = (
    "结算期间：2026Q1　　反馈粒度：按季　　统筹区：示例统筹区　　"
    "数据来源：医保办投递的清算反馈导出　　本表不含患者可识别字段"
)

LONG_REMARK = (
    "科室上报说明：本批次中该科室内诊疗活动较上期有所变化，床位使用与耗材领用口径经医保办与院内"
    "财务对账后确认一致；结算清单的 14 类费用分项由 HIS 计费端按医保清单口径同步生成，与院内成本表"
    "的会计科目归集口径不同属正常差异，需按科室逐笔核对。"
)
LONG_REMARK = LONG_REMARK * 12  # 超长字段：数千字


def _row(
    seq: str,
    list_no: str,
    period: str,
    dept: str,
    diag_name: str,
    diag_code: str,
    drg: str,
    fees: list[str],
    delta: str,
    admit: str,
    discharge: str,
    med_type: str,
    treat_cat: str,
    physician: str,
    remark: str,
    truncate_after: int | None = None,
) -> list[str]:
    """构造一行；delta = 金额合计 - 14 类费用之和（'' 表示一致）。"""
    values = list(fees)
    if delta == "":
        total = f"{sum(float(v) for v in values):.2f}"
    else:
        total = f"{sum(float(v) for v in values) + float(delta):.2f}"
    row = [
        seq, list_no, period, dept, diag_name, diag_code, drg, total, *values,
        admit, discharge, med_type, treat_cat, physician, remark,
    ]
    if truncate_after is not None:
        row = row[:truncate_after]
    return row


# --- 数据行定义 -------------------------------------------------------
# 科别「心血管内科」在 xlsx 中跨第 2、3 行合并（合并单元格样例）
DATA_ROWS: list[list[str]] = [
    _row("1", "LIST-EXAMPLE-0001", "2026Q1", "神经内科", "急性脑梗死", "I63.900", "CV11",
         ["2600.00", "820.00", "1450.00", "1180.00", "2260.00", "0.00", "760.00",
          "430.00", "2500.00", "0.00", "0.00", "560.00", "0.00", "800.00"], "",
         "2026-01-05", "2026-01-18", "1", "1", "李頔", "结算口径与院内一致，核对无误。"),
    # 首条差异：14 类费用之和比金额合计多 120.00 元（R5 勾稽不符）
    _row("2", "LIST-EXAMPLE-0002", "2026Q1", "心血管内科", "不稳定性心绞痛", "I20.900", "CV13",
         ["3200.00", "1180.00", "1450.00", "1680.00", "2760.00", "0.00", "940.00",
          "620.00", "4180.00", "0.00", "0.00", "700.00", "0.00", "680.00"], "-120.00",
         "2026-01-09", "2026-01-24", "1", "1", "李頔", "结算金额与费用分项存在差额，需逐项复核。"),
    _row("3", "LIST-EXAMPLE-0003", "2026Q1", "心血管内科", "急性心肌梗死", "I21.900", "CV14",
         ["4100.00", "1520.00", "2260.00", "2380.00", "3560.00", "4200.00", "1240.00",
          "980.00", "5680.00", "0.00", "0.00", "920.00", "0.00", "1420.00"], "",
         "2026-02-02", "2026-02-19", "1", "1", "周砚秋", "行内各分项与合计一致。"),
    # 期间粒度与批次元数据不符：批次元数据为「按季」，本行结算期间是月度
    _row("4", "LIST-EXAMPLE-0004", "2026-04", "骨科", "股骨颈骨折", "S72.001", "OR05",
         ["5200.00", "1460.00", "1980.00", "1860.00", "4820.00", "6100.00", "1420.00",
          "1120.00", "3260.00", "0.00", "0.00", "760.00", "0.00", "920.00"], "",
         "2026-04-03", "2026-04-21", "1", "1", "周砚秋", "本行期间与批次反馈粒度不一致。"),
    # 行被截断：物理列数少于表头 → 末三类费用缺列，勾稽不可判
    _row("5", "LIST-EXAMPLE-0005", "2026Q1", "神经内科", "脑梗脑后遗症", "I69.300", "CV12",
         ["3100.00", "980.00", "1620.00", "1340.00", "2480.00", "0.00", "820.00",
          "520.00", "2760.00", "0.00", "0.00", "0.00", "0.00", "0.00"], "",
         "2026-02-11", "2026-03-03", "1", "1", "李頔", "本行费用分项列缺失，导出时行被截断。",
         truncate_after=19),
    # 脏行：只有序号，其余全空
    ["6"] + [""] * (len(COLUMNS) - 1),
    # 超长字段 + 生僻字；该科室在成本侧无对应数据（缺院内成本侧依据）
    _row("7", "LIST-EXAMPLE-0007", "2026Q1", "肿瘤内科", "肝脏恶性肿瘤", "C22.900", "ON03",
         ["6100.00", "1680.00", "3540.00", "2980.00", "5240.00", "1800.00", "1860.00",
          "2140.00", "8460.00", "0.00", "420.00", "980.00", "0.00", "1160.00"], "",
         "2026-02-24", "2026-03-22", "1", "1", "李頔", LONG_REMARK),
    _row("8", "LIST-EXAMPLE-0008", "2026Q1", "骨科", "腰椎间盘突出症", "M51.202", "OR07",
         ["2400.00", "760.00", "1180.00", "860.00", "2140.00", "0.00", "620.00",
          "340.00", "1620.00", "0.00", "0.00", "420.00", "0.00", "280.00"], "",
         "2026-03-05", "2026-03-14", "1", "1", "周砚秋", "行内各分项与合计一致。"),
]

# --- 院内成本侧（HRP 只读视图导出快照）-------------------------------
# 按 (结算期间, 科室, 病组) 分会计科目行；科目口径与医保清单分项同名但归集规则不同，
# 因此小计与清算反馈的金额合计存在小额口径差 —— 这正是院内成本侧要核对的那部分。
COST_COLUMNS = [
    "结算期间", "科室编码", "科室名称", "会计科目编码", "科目名称", "发生额",
    "成本凭证号", "病组码", "口径版本",
]
ACCOUNT_CODE = {
    "床位费": "660201", "诊察费": "660202", "检查费": "660204", "化验费": "660206",
    "治疗费": "660205", "手术费": "660209", "护理费": "660207", "卫生材料费": "660208",
    "西药费": "660203", "中药饮片费": "660210", "中成药费": "660211",
    "一般诊疗费": "660212", "挂号费": "660213", "其他费": "660299",
}

COST_GROUPS: list[tuple[str, str, str, str, list[tuple[str, str]]]] = [
    ("2026Q1", "DEPT-NU", "神经内科", "CV11", [
        ("床位费", "2600.00"), ("诊察费", "820.00"), ("检查费", "1450.00"),
        ("化验费", "1180.00"), ("治疗费", "2260.00"), ("护理费", "760.00"),
        ("卫生材料费", "430.00"), ("西药费", "2500.00"), ("一般诊疗费", "560.00"),
        ("其他费", "700.00"),
    ]),
    ("2026Q1", "DEPT-NU", "神经内科", "CV12", [
        ("床位费", "3100.00"), ("诊察费", "980.00"), ("检查费", "1620.00"),
        ("化验费", "1340.00"), ("治疗费", "2480.00"), ("护理费", "820.00"),
        ("卫生材料费", "520.00"), ("西药费", "2760.00"), ("一般诊疗费", "400.00"),
        ("其他费", "400.00"),
    ]),
    ("2026Q1", "DEPT-CV", "心血管内科", "CV13", [
        ("床位费", "3200.00"), ("诊察费", "1180.00"), ("检查费", "1450.00"),
        ("化验费", "1680.00"), ("治疗费", "2760.00"), ("护理费", "940.00"),
        ("卫生材料费", "620.00"), ("西药费", "4180.00"), ("一般诊疗费", "700.00"),
        ("其他费", "600.00"),
    ]),
    ("2026Q1", "DEPT-CV", "心血管内科", "CV14", [
        ("床位费", "4100.00"), ("诊察费", "1520.00"), ("检查费", "2260.00"),
        ("化验费", "2380.00"), ("治疗费", "3560.00"), ("手术费", "4200.00"),
        ("护理费", "1240.00"), ("卫生材料费", "980.00"), ("西药费", "5680.00"),
        ("一般诊疗费", "920.00"), ("其他费", "1400.00"),
    ]),
    ("2026Q1", "DEPT-OR", "骨科", "OR07", [
        ("床位费", "2400.00"), ("诊察费", "760.00"), ("检查费", "1180.00"),
        ("化验费", "860.00"), ("治疗费", "2140.00"), ("护理费", "620.00"),
        ("卫生材料费", "340.00"), ("西药费", "1620.00"), ("一般诊疗费", "420.00"),
        ("其他费", "240.00"),
    ]),
    # 骨科 OR05 的成本侧尚未结账（本期未出账）→ 清算反馈第 4 行同样无成本锚点
]


def _build_cost_rows() -> list[list[str]]:
    rows: list[list[str]] = []
    for period, dept_code, dept_name, drg, items in COST_GROUPS:
        voucher_prefix = f"VOUCHER-EXAMPLE-{dept_code.replace('DEPT-', '')}-{drg}"
        for idx, (account_name, amount) in enumerate(items, start=1):
            voucher = f"{voucher_prefix}-{idx:02d}"
            rows.append([
                period, dept_code, dept_name, ACCOUNT_CODE[account_name], account_name,
                amount, voucher, drg, "HRP-2026.1",
            ])
    return rows


COST_ROWS: list[list[str]] = _build_cost_rows()


def build_xlsx(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "结算清单反馈"

    ws.cell(row=1, column=1, value=BATCH_TITLE).font = Font(bold=True, size=13)
    ws.cell(row=2, column=1, value=BATCH_META_LINE)
    ws.cell(row=3, column=1, value="本表由医保办按结算清单格式导出；行 4 为字段表头。")
    for idx, name in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=4, column=idx, value=name)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center")

    for offset, values in enumerate(DATA_ROWS):
        row_no = 5 + offset
        for col_idx, value in enumerate(values, start=1):
            if value == "":
                continue  # 物理缺列：不在该行写入任何单元格
            ws.cell(row=row_no, column=col_idx, value=value)

    # 合并单元格样例：科别列跨数据行 2、3（xlsx 第 6、7 行）
    ws.merge_cells(start_row=6, start_column=4, end_row=7, end_column=4)

    widths = {1: 6, 2: 22, 3: 12, 4: 14, 5: 20, 6: 14, 7: 10}
    for idx in range(1, len(COLUMNS) + 1):
        ws.column_dimensions[get_column_letter(idx)].width = widths.get(idx, 13)
    ws.column_dimensions[get_column_letter(len(COLUMNS))].width = 60
    ws.freeze_panes = "A5"

    wb.save(path)


def build_csv(path: Path) -> None:
    """同源 CSV，GB18030 编码（现场导出常见编码）。"""
    lines: list[list[str]] = [
        [BATCH_TITLE],
        [BATCH_META_LINE],
        ["本表由医保办按结算清单格式导出；行 4 为字段表头。"],
        COLUMNS,
        *DATA_ROWS,
    ]
    with path.open("w", encoding="gb18030", newline="", errors="replace") as fh:
        writer = csv.writer(fh)
        for line in lines:
            writer.writerow(line)


def build_cost_csv(path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(COST_COLUMNS)
        writer.writerows(COST_ROWS)


def main() -> int:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    build_xlsx(SAMPLES / "settlement_feedback_sample.xlsx")
    build_csv(SAMPLES / "settlement_feedback_sample.csv")
    build_cost_csv(SAMPLES / "cost_side_hrp_export.csv")
    print(f"样例已生成：{SAMPLES}")
    for name in sorted(p.name for p in SAMPLES.iterdir()):
        print(f"  - {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
