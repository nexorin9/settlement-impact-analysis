"""制度条款种子：官方原文 + 文号 + 适用范围。

判定依据必须能指到「文件 + 文号 + 条款 + 原文」，否则不得出结论。
本文件收录本轮判定实际引用到的官方条款；院内自定制度（医保管理办法等）
的条款索引由制度条款索引任务从院内投递目录构建，不在此硬编码。
"""
from __future__ import annotations

from ..canonical import Basis, PolicyClause

# 依据出处：domain/ 在仓库根（相对本轮 round 目录为 ../../domain/），不随产品发布
CORPUS_ROOT = "domain"

CLAUSES: dict[str, PolicyClause] = {
    "R1": PolicyClause(
        clause_no="二（一）",
        doc_no="医保办发〔2024〕",
        title="国家医疗保障局办公室关于印发按病组(DRG)和病种分值(DIP)付费2.0版分组方案并深入推进相关工作的通知",
        text="按季度或月及时全面地向医疗机构反馈DRG/DIP入组、结算等情况，指导医疗机构调整规范行为。",
        scope="清算反馈的期间键与反馈粒度",
        effective_from="2024-07-31",
        version="2.0版分组",
        source_file=f"{CORPUS_ROOT}/corpus/grouper/drg_dip_20_notice_国家医保局办公室关于印发按病组DRG和病种分值DIP付费20版分组方案并深入推进.html",
    ),
    "R2": PolicyClause(
        clause_no="第三十六条",
        doc_no="国家医疗保障局令第2号",
        title="医疗机构医疗保障定点管理暂行办法",
        text=(
            "经办机构或其委托符合规定的第三方机构，对定点医疗机构开展绩效考核，建立动态管理机制。"
            "考核结果与年终清算、质量保证金退还、协议续签等挂钩。"
        ),
        scope="差异条目必须绑定依据的依据计数门",
        effective_from="2021-02-01",
        version="2021年令第2号",
        source_file=f"{CORPUS_ROOT}/corpus/regulation/hosp_fixed_mgmt_no2_医疗机构医疗保障定点管理暂行办法医保局2号令.html",
    ),
    "R3": PolicyClause(
        clause_no="§4",
        doc_no="医保办发〔2021〕34号",
        title="医疗保障基金结算清单字段规范",
        text="清单是医保结算唯一依据，DRG/DIP 分组全部基于清单而非首页。",
        scope="证据来源白名单",
        effective_from="2021-06",
        version="193项版",
        source_file=f"{CORPUS_ROOT}/dictionaries/医保结算清单字段规范.md",
    ),
    "R4": PolicyClause(
        clause_no="§3",
        doc_no="医保办发〔2021〕34号",
        title="医疗保障基金结算清单字段规范",
        text="质控硬校验（DIP 试点通用）：主诊断有且只有一个，否则校验不通过；手术操作不为空时主手术操作有且只有一个；离院方式为 2 或 3 时拟接收机构名称、代码必有值。",
        scope="清单硬校验集合算子",
        effective_from="2021-06",
        version="193项版",
        source_file=f"{CORPUS_ROOT}/dictionaries/医保结算清单字段规范.md",
    ),
    "R5": PolicyClause(
        clause_no="§1 医疗收费信息分区",
        doc_no="医保办发〔2021〕34号",
        title="医疗保障基金结算清单字段规范",
        text=(
            "与医疗住院收费票据口径一致：结算期间、金额合计、甲乙类/自费/其他、"
            "14 类费用（床位/诊察/检查/化验/治疗/手术/护理/卫生材料/西药/中药饮片/中成药/"
            "一般诊疗/挂号/其他）、医保统筹基金支付等"
        ),
        scope="14 类费用分项与金额合计的勾稽口径",
        effective_from="2021-06",
        version="193项版",
        source_file=f"{CORPUS_ROOT}/dictionaries/医保结算清单字段规范.md",
    ),
    "R6": PolicyClause(
        clause_no="二（一）",
        doc_no="医保办发〔2024〕",
        title="国家医疗保障局办公室关于印发按病组(DRG)和病种分值(DIP)付费2.0版分组方案并深入推进相关工作的通知",
        text="医疗机构不得将DRG/DIP病组（病种）支付标准作为限额对医务人员进行考核或与绩效分配指标挂钩。",
        scope="出站载荷字段白名单护栏",
        effective_from="2024-07-31",
        version="2.0版分组",
        source_file=f"{CORPUS_ROOT}/corpus/grouper/drg_dip_20_notice_国家医保局办公室关于印发按病组DRG和病种分值DIP付费20版分组方案并深入推进.html",
    ),
    "R7": PolicyClause(
        clause_no="§1-2",
        doc_no="医保办发〔2019〕36号",
        title="国家医疗保障DRG分组与付费技术规范 / CHS-DRG分组方案",
        text="26 个 MDC → 376 个 ADRG → DRG 细分组；DRG 以住院费用或住院时间的变异系数 CV<1 为分类节点。",
        scope="分组路径匹配（病组码 → MDC / ADRG 类与类型）",
        effective_from="2019-10",
        version="CHS-DRG-1.1",
        source_file=f"{CORPUS_ROOT}/groupers/CHS-DRG分组逻辑.md",
    ),
    "R8": PolicyClause(
        clause_no="第三十八条",
        doc_no="国务院令第735号",
        title="医疗保障基金使用监督管理条例",
        text="定点医药机构不得分解住院、挂床住院、重复收费、超标准收费、分解项目收费、串换药品医用耗材诊疗项目等。",
        scope="违规类差异分类（只分类不认定，须人工复核）",
        effective_from="2021-05-01",
        version="2021年令第735号",
        source_file=f"{CORPUS_ROOT}/rules/医保违规负面清单.md",
    ),
}


def clause_for(rule_id: str) -> PolicyClause:
    """取规则对应的制度条款原文。"""
    try:
        return CLAUSES[rule_id]
    except KeyError as exc:  # pragma: no cover - 规则与条款一一对应，缺则说明配置漏了
        raise KeyError(f"规则 {rule_id} 没有对应的制度条款") from exc


def basis_for(rule_id: str, basis_status: str = "official") -> Basis:
    """取规则对应的判定依据（文件 + 文号 + 条款 + 原文摘录）。"""
    clause = clause_for(rule_id)
    return Basis(
        file=clause.source_file,
        doc_no=clause.doc_no,
        clause=clause.clause_no,
        quote=clause.text,
        basis_status=basis_status,
    )
