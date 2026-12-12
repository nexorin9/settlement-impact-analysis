"""金标准夹具序列化器。

重要：本脚本不是规则生成器。每条用例的场景与 expected_verdict 都是人工设定的
（见下方 ANNOTATED 清单），脚本只负责把人工标注展开成统一的 input 字段与 14 类
费用分项，绝不调用产品判定内核去「跑出」期望值——那是自证循环，明令禁止。
重跑本脚本会得到逐字节相同的 cases.jsonl。
"""
from __future__ import annotations

import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from settlement_impact.canonical import FEE_CATEGORIES

# (case_id, 科别, 病组码, 期间, 批次期间, 批次粒度, 金额合计, 差额, 场景类别, 覆盖字段)
# 差额 = 金额合计 - 14 类费用之和；>0.01 判差异，<=0.01 判一致。
# 场景类别决定人工标注的 expected_verdict：
#   diff        -> 可判定-差异（正例）
#   within_tol  -> 可判定-一致（负例：金额容差内）
#   boundary    -> 可判定-一致（负例：应判错，差额恰为容差边界）
#   missing_col -> 待核实（负例：字段缺失）
#   period      -> 待核实（负例：口径冲突/期间不符）
#   source      -> 待核实（负例：证据来源不符）
#   hardcheck   -> 应排除（负例：应拒绝，清单硬校验不通过）
#   group       -> 待核实（负例：应判不出，病组分组路径无法识别）
ANNOTATED: list[tuple[str, str, str, str, str, str, str, str, str, dict]] = []


def _add(cid, dept, drg, period, batch, gran, total, diff, category, extra=None):
    ANNOTATED.append((cid, dept, drg, period, batch, gran, total, diff, category, extra or {}))


# --- 正例 30 例：明确费用勾稽差异，期间/诊断/分组齐备，锚点可装配 ---
_pos = [
    ("G001", "心血管内科", "CV13", "2026Q1", "2026Q1", "按季", "1200.00", "120.00"),
    ("G002", "呼吸内科", "BR21", "2026Q1", "2026Q1", "按季", "980.50", "60.00"),
    ("G003", "普外科", "GE19", "2026Q1", "2026Q1", "按季", "2350.00", "340.25"),
    ("G004", "骨科", "IC29", "2026Q1", "2026Q1", "按季", "3120.80", "88.00"),
    ("G005", "神经内科", "BR10", "2026Q1", "2026Q1", "按季", "1560.00", "210.00"),
    ("G006", "消化内科", "GE02", "2026Q1", "2026Q1", "按季", "790.00", "35.50"),
    ("G007", "泌尿外科", "GU13", "2026Q1", "2026Q1", "按季", "1880.00", "75.00"),
    ("G008", "妇产科", "OB15", "2026Q1", "2026Q1", "按季", "1420.60", "99.90"),
    ("G009", "儿科", "PA01", "2026Q1", "2026Q1", "按季", "640.00", "52.00"),
    ("G010", "内分泌科", "ED03", "2026Q1", "2026Q1", "按季", "1100.00", "130.00"),
    ("G011", "肾内科", "GU04", "2026Q1", "2026Q1", "按季", "2040.00", "155.00"),
    ("G012", "肿瘤科", "NE05", "2026Q1", "2026Q1", "按季", "5680.00", "620.00"),
    ("G013", "心胸外科", "CV32", "2026Q1", "2026Q1", "按季", "4320.00", "410.00"),
    ("G014", "耳鼻喉科", "ENT7", "2026Q1", "2026Q1", "按季", "870.00", "41.00"),
    ("G015", "眼科", "OP01", "2026Q1", "2026Q1", "按季", "760.00", "28.00"),
    ("G016", "皮肤科", "SK09", "2026Q1", "2026Q1", "按季", "530.00", "19.00"),
    ("G017", "急诊科", "EM01", "2026Q1", "2026Q1", "按季", "690.00", "23.00"),
    ("G018", "重症医学科", "IC01", "2026Q1", "2026Q1", "按季", "8760.00", "980.00"),
    ("G019", "麻醉科", "AN02", "2026Q1", "2026Q1", "按季", "910.00", "46.00"),
    ("G020", "康复科", "RE03", "2026Q1", "2026Q1", "按季", "830.00", "33.00"),
    ("G021", "中医科", "TCM1", "2026Q1", "2026Q1", "按季", "720.00", "27.00"),
    ("G022", "血液科", "BL04", "2026Q1", "2026Q1", "按季", "3980.00", "455.00"),
    ("G023", "风湿免疫科", "IM08", "2026Q1", "2026Q1", "按季", "1250.00", "68.00"),
    ("G024", "新生儿科", "NEO2", "2026Q1", "2026Q1", "按季", "1580.00", "112.00"),
    ("G025", "胸外科", "TH12", "2026Q1", "2026Q1", "按季", "3760.00", "390.00"),
    ("G026", "神经外科", "NS21", "2026Q1", "2026Q1", "按季", "5210.00", "575.00"),
    ("G027", "肝胆外科", "HP09", "2026Q1", "2026Q1", "按季", "2870.00", "230.00"),
    ("G028", "呼吸介入科", "BR33", "2026Q1", "2026Q1", "按季", "1640.00", "96.00"),
    ("G029", "血管外科", "VS07", "2026Q1", "2026Q1", "按季", "2490.00", "178.00"),
    ("G030", "老年医学科", "GE60", "2026Q1", "2026Q1", "按季", "1130.00", "71.00"),
]
for r in _pos:
    _add(*r, "diff")

# --- 负例 30 例：七类覆盖，负样本占比 50% ---
# 金额容差内（应判一致）4
for cid, dept, drg, total in [
    ("N001", "心血管内科", "CV13", "1000.00"),
    ("N002", "呼吸内科", "BR21", "880.00"),
    ("N003", "普外科", "GE19", "1500.00"),
    ("N004", "骨科", "IC29", "2200.00"),
]:
    _add(cid, dept, drg, "2026Q1", "2026Q1", "按季", total, "0.00", "within_tol")

# 应判错：差额恰为容差边界 0.01（应判一致，不因浮点误差误判差异）3
for cid, dept, drg, total in [
    ("N005", "消化内科", "GE02", "760.00"),
    ("N006", "泌尿外科", "GU13", "1320.00"),
    ("N007", "内分泌科", "ED03", "1090.00"),
]:
    _add(cid, dept, drg, "2026Q1", "2026Q1", "按季", total, "0.01", "boundary")

# 字段缺失（缺费用分项列 -> 待核实）5
for cid, dept, drg, total, col in [
    ("N008", "神经内科", "BR10", "1450.00", "卫生材料费"),
    ("N009", "妇产科", "OB15", "1680.00", "检查费"),
    ("N010", "儿科", "PA01", "620.00", "西药费"),
    ("N011", "肿瘤科", "NE05", "4900.00", "化验费"),
    ("N012", "眼科", "OP01", "730.00", "治疗费"),
]:
    _add(cid, dept, drg, "2026Q1", "2026Q1", "按季", total, "0.00", "missing_col", {"缺列": [col]})

# 口径冲突：期间不符（待核实）5
for cid, dept, drg, total in [
    ("N013", "普外科", "GE19", "2100.00"),
    ("N014", "骨科", "IC29", "3050.00"),
    ("N015", "呼吸内科", "BR21", "940.00"),
    ("N016", "肾内科", "GU04", "1980.00"),
    ("N017", "血液科", "BL04", "3700.00"),
]:
    _add(cid, dept, drg, "2026-02", "2026Q1", "按季", total, "50.00", "period")

# 证据来源不符：主诊断取自病案首页（待核实）4
for cid, dept, drg, total in [
    ("N018", "心血管内科", "CV13", "1180.00"),
    ("N019", "消化内科", "GE02", "830.00"),
    ("N020", "神经外科", "NS21", "5400.00"),
    ("N021", "重症医学科", "IC01", "9200.00"),
]:
    _add(cid, dept, drg, "2026Q1", "2026Q1", "按季", total, "90.00", "source", {"诊断来源": "病案首页"})

# 应拒绝：清单硬校验不通过（应排除）4
for cid, dept, drg, total, kind in [
    ("N022", "普外科", "GE19", "2300.00", "主诊断计数"),
    ("N023", "骨科", "IC29", "2800.00", "主手术计数"),
    ("N024", "妇产科", "OB15", "1500.00", "离院方式联动"),
    ("N025", "急诊科", "EM01", "700.00", "主诊断计数"),
]:
    _add(cid, dept, drg, "2026Q1", "2026Q1", "按季", total, "60.00", "hardcheck", {"硬校验失败": kind})

# 应判不出：病组分组路径无法识别（待核实）5
for cid, dept, drg, total in [
    ("N026", "康复科", "RE03", "810.00"),
    ("N027", "中医科", "TCM1", "690.00"),
    ("N028", "皮肤科", "SK09", "520.00"),
    ("N029", "麻醉科", "AN02", "890.00"),
    ("N030", "老年医学科", "GE60", "1080.00"),
]:
    _add(cid, dept, drg, "2026Q1", "2026Q1", "按季", total, "40.00", "group", {"病组无法匹配": True})


EXPECTED = {
    "diff": "可判定-差异",
    "within_tol": "可判定-一致",
    "boundary": "可判定-一致",
    "missing_col": "待核实",
    "period": "待核实",
    "source": "待核实",
    "hardcheck": "应排除",
    "group": "待核实",
}
BASIS = {
    "diff": "医保办发〔2021〕34号 §1 医疗收费信息分区（费用勾稽）",
    "within_tol": "医保办发〔2021〕34号 §1（容差内一致）",
    "boundary": "医保办发〔2021〕34号 §1（容差边界，不误判差异）",
    "missing_col": "医保办发〔2021〕34号 §1（缺列不可勾稽）",
    "period": "医保办发〔2024〕 二（一）（期间反馈粒度）",
    "source": "医保办发〔2021〕34号 §4（证据来源白名单）",
    "hardcheck": "医保办发〔2021〕34号 §3（清单硬校验）",
    "group": "医保办发〔2019〕36号（CHS-DRG 分组路径）",
}
ROLE = {"diff": "医保办结算专员", "within_tol": "财务成本岗", "boundary": "医保办结算专员",
        "missing_col": "财务成本岗", "period": "医保办结算专员", "source": "医保办主任",
        "hardcheck": "医保办主任", "group": "医保办结算专员"}


def _q(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _fees(total: str, diff: str, missing: list[str]) -> dict[str, str]:
    """把 14 类费用展开，使 sum(fees) == total - diff（尾差补到「其他费」）。"""
    target = Decimal(total) - Decimal(diff)
    weights = [Decimal(i + 1) for i in range(len(FEE_CATEGORIES))]
    wsum = sum(weights, Decimal(0))
    fees: dict[str, str] = {}
    allocated = Decimal("0")
    for i, name in enumerate(FEE_CATEGORIES):
        if name in missing:
            continue
        amt = (target * weights[i] / wsum).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        fees[name] = _q(amt)
        allocated += amt
    if "其他费" in fees:
        fees["其他费"] = _q(Decimal(fees["其他费"]) + (target - allocated))
    return fees


def build_case(row: tuple) -> dict:
    cid, dept, drg, period, batch, gran, total, diff, category, extra = row
    missing = list(extra.get("缺列", []))
    fees = _fees(total, diff, missing)
    inp: dict = {
        "结算期间": period,
        "批次期间": batch,
        "批次粒度": gran,
        "科别": dept,
        "病组码": drg,
        "金额合计": total,
        "费用分项": fees,
        "缺列": missing,
        "主诊断": {"名称": "人工标注占位诊断", "代码": "DX-PLACEHOLDER", "来源": "结算清单", "计数": 1},
        "主手术计数": 1,
        "离院方式": "1",
        "拟接收机构": {"名称": "", "代码": ""},
        "制度条款候选": [BASIS[category]],
        "成本侧行": [{"科室编码": "H-" + drg, "科目编码": "5001", "发生额": total, "凭证号": "V-" + cid}],
    }
    if "诊断来源" in extra:
        inp["主诊断"]["来源"] = extra["诊断来源"]
    if "硬校验失败" in extra:
        kind = extra["硬校验失败"]
        if kind == "主诊断计数":
            inp["主诊断"]["计数"] = 0
        elif kind == "主手术计数":
            inp["主手术计数"] = 2
        elif kind == "离院方式联动":
            inp["离院方式"] = "2"  # 转院，须填拟接收机构，此处留空
    if extra.get("病组无法匹配"):
        inp["病组可匹配"] = False
    return {
        "case_id": cid,
        "input": inp,
        "expected_verdict": EXPECTED[category],
        "expected_basis": BASIS[category],
        "is_negative": category != "diff",
        "annotator_role": ROLE[category],
        "category": category,
    }


def main() -> None:
    out_dir = Path(__file__).resolve().parents[1] / "tests" / "gold"
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = [build_case(row) for row in ANNOTATED]
    assert len(cases) == 60
    assert sum(1 for c in cases if c["is_negative"]) == 30
    lines = [json.dumps(c, ensure_ascii=False, sort_keys=True) for c in cases]
    (out_dir / "cases.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(cases)} gold cases -> {out_dir / 'cases.jsonl'}")


if __name__ == "__main__":
    main()
