"""统一内部结构 —— 三种取数形态归一后的唯一数据契约。

文件投递（清算反馈 xlsx/csv）、HRP 只读视图、院内厂商正式接口三条路，
都必须产出本模块定义的结构；差异只能来自口径，不能来自结构。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Mapping

# 14 类费用 ——《医疗保障基金结算清单填写规范》医疗收费信息分区
FEE_CATEGORIES: tuple[str, ...] = (
    "床位费", "诊察费", "检查费", "化验费", "治疗费", "手术费", "护理费",
    "卫生材料费", "西药费", "中药饮片费", "中成药费", "一般诊疗费", "挂号费", "其他费",
)

# 结算清单流水号 —— 结算记录的权威标识
LIST_NO = "结算清单流水号"


@dataclass(frozen=True)
class BatchMeta:
    """批次元数据：从清算反馈文件头读出的期间与反馈粒度。"""

    period: str
    granularity: str
    region: str
    source_path: str
    encoding: str = ""
    header_row_no: int = 0
    total_rows: int = 0


@dataclass(frozen=True)
class SettlementRow:
    """清算反馈的一行（已归一）。"""

    list_no: str
    period: str
    dept_name: str
    main_diagnosis_name: str
    main_diagnosis_code: str
    drg_code: str
    total_amount: Decimal
    fees: Mapping[str, Decimal]
    admit_date: str
    discharge_date: str
    medical_type: str
    treatment_category: str
    physician: str
    remark: str
    source_row_no: int
    raw: Mapping[str, str] = field(default_factory=dict)
    missing_columns: tuple[str, ...] = ()
    # 质控与证据来源字段（R3/R4）；默认值保证竖切样例与旧调用不受影响
    main_diagnosis_count: int = 1
    main_procedure_count: int = 1
    diagnosis_source: str = "结算清单"
    discharge_mode: str = ""
    receiving_facility_name: str = ""
    receiving_facility_code: str = ""
    group_matchable: bool = True


@dataclass(frozen=True)
class CostRow:
    """院内成本侧的一行（HRP 只读视图口径）。"""

    period: str
    dept_code: str
    dept_name: str
    account_code: str
    account_name: str
    amount: Decimal
    voucher_no: str
    drg_code: str
    caliber_version: str
    source_row_no: int = 0


@dataclass(frozen=True)
class PolicyClause:
    """制度条款：条款号 + 文号 + 原文摘录 + 适用范围。"""

    clause_no: str
    doc_no: str
    title: str
    text: str
    scope: str
    effective_from: str
    version: str
    source_file: str


@dataclass(frozen=True)
class EvidenceAnchor:
    """三处依据锚点中的一处。"""

    kind: str  # settlement_row | cost_row | policy_clause
    label: str
    source_ref: str
    locator: str
    excerpt: str


@dataclass(frozen=True)
class Basis:
    """判定依据：文件 + 文号 + 条款 + 原文摘录 + 依据强度。"""

    file: str
    doc_no: str
    clause: str
    quote: str
    basis_status: str = "official"  # official | inferred
