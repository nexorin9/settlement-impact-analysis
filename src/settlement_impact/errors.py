"""错误码与问题记录。

统一错误码字典在后续任务补全；此处先落本轮竖切实际用到的码，
每个码带中文释义，便于运行摘要按码分组。
"""
from __future__ import annotations

from dataclasses import dataclass

ERROR_CODES: dict[str, str] = {
    "MISSING_COLUMN": "字段缺失：行被截断或表头缺列，相关判定不可判",
    "COERCION_FAILED": "类型强转失败：金额或日期无法解析，保留原始字符串",
    "DIRTY_ROW_SKIPPED": "脏行：关键标识为空，行已跳过并记录行号",
    "PROBE_PLAN_INVALID": "探查计划非法：维度或目标不合法，已降级为确定性默认计划",
    "MISSING_BASIS": "依据不足：未绑定任何依据锚点，按 R2 拒判不出结论",
    "DB_UNREACHABLE": "只读视图连不上：本批相关差异标为待核实（缺数据）",
    "COLUMN_RENAMED": "视图字段改名：回显实际列名供人工映射",
    "DB_NO_PERMISSION": "只读账号无 SELECT 权限",
    "DECODE_ERROR": "取数结果非 UTF-8，解码失败",
    "SQL_NOT_ALLOWED": "非 SELECT 语句被拒绝执行",
    "VENDOR_ERROR_CODE": "厂商接口回执错误码",
    "VENDOR_TIMEOUT": "厂商接口超时",
    "PARTIAL_OK": "厂商接口部分成功",
    "ILLEGAL_TRANSITION": "非法状态跃迁被拒",
    "GUARD_BLOCKED": "出站载荷命中字段白名单护栏，未外发",
    "MODEL_TIMEOUT": "模型端点超时",
    "MODEL_5XX": "模型端点 5xx",
    "MODEL_4XX": "模型端点 4xx，不重试",
    "MODEL_JSON_UNPARSEABLE": "模型输出经鲁棒修复仍不可解析",
    "IR_INVALID": "IR 结构校验未通过，不产出半成品材料",
    "POLICY_PARSE_FAILED": "制度文件解析失败：条款号/文号/原文不全，显式记行号不静默跳过",
}


@dataclass(frozen=True)
class Issue:
    """一条可观测的问题：错码 + 行号 + 说明，绝不静默丢行。"""

    code: str
    message: str
    row_no: int = 0
    column: str = ""
    raw: str = ""

    def describe(self) -> str:
        where = f"第{self.row_no}行" if self.row_no else ""
        col = f"「{self.column}」" if self.column else ""
        return f"[{self.code}] {where}{col} {self.message}".strip()
