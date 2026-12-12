"""可观测性：结构化运行日志 + 错误码字典 + 运行摘要。

长输出写 round 根 logs/ 目录（不是项目子目录）；一次运行摘要含处理条目数、
各状态计数、失败条目数与错误码分组。
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .errors import ERROR_CODES, Issue

# 错误码处置建议（覆盖全部代码中出现的码）
ERROR_ADVICE: dict[str, str] = {
    "DB_UNREACHABLE": "检查 $HRP_DB_* 配置与院内网络；本批相关差异标待核实（缺数据），不猜成本",
    "COLUMN_RENAMED": "按回显的实际列名在院内维护表补映射，再重跑取数",
    "DB_NO_PERMISSION": "向 DBA 申请只读账号的 SELECT 权限",
    "DECODE_ERROR": "确认视图输出编码为 UTF-8，或补编码探测候选",
    "MISSING_COLUMN": "缺列相关判定已拒判，补齐源文件列或按缺列口径人工核实",
    "COERCION_FAILED": "核对金额/日期原始字符串，修正源数据格式",
    "SQL_NOT_ALLOWED": "探查计划必须用 SELECT/WITH 开头，禁止写操作与多语句",
    "VENDOR_ERROR_CODE": "查厂商回执错误码含义，按回执处理",
    "VENDOR_TIMEOUT": "检查院内厂商接口连通性，稍后重投",
    "PARTIAL_OK": "部分条目未成功，查看未成功清单逐条补取",
    "MISSING_BASIS": "未绑定依据锚点，按 R2 拒判，补锚点后再出结论",
    "ILLEGAL_TRANSITION": "状态机拒绝非法跃迁，按合法路径推进",
    "GUARD_BLOCKED": "载荷命中 R6 白名单护栏，移除禁用字段后人工确认重投",
    "MODEL_TIMEOUT": "检查模型端点与 $MODEL_TIMEOUT，已按退避重试后降级",
    "MODEL_5XX": "模型端点服务端错误，已退避重试后降级",
    "MODEL_4XX": "模型端点 4xx 未重试，检查配置与请求体",
    "MODEL_JSON_UNPARSEABLE": "模型输出经鲁棒修复仍不可解析，该条标待核实，不推进状态",
    "PROBE_PLAN_INVALID": "探查计划非法，已降级为确定性默认计划",
    "IR_INVALID": "IR 缺必备字段，未产出半成品材料",
    "POLICY_PARSE_FAILED": "制度文件条款解析失败，补文号/条款号/原文",
    "DIRTY_ROW_SKIPPED": "脏行已跳过但保留行号，可按行号回查原表",
}


def error_code_dictionary() -> dict[str, dict[str, str]]:
    """完整错误码字典：中文释义 + 处置建议。"""
    codes = set(ERROR_CODES) | set(ERROR_ADVICE)
    return {
        code: {
            "meaning": ERROR_CODES.get(code, "（未在竖切字典登记，见本模块处置建议）"),
            "advice": ERROR_ADVICE.get(code, "查看结构化日志定位行号与阶段"),
        }
        for code in sorted(codes)
    }


@dataclass
class RunSummary:
    batch: str
    processed: int
    state_counts: dict[str, int]
    failed: int
    error_breakdown: dict[str, int]
    elapsed_ms: int
    at: str

    def to_dict(self) -> dict:
        return {
            "batch": self.batch, "processed": self.processed,
            "state_counts": self.state_counts, "failed": self.failed,
            "error_breakdown": self.error_breakdown,
            "elapsed_ms": self.elapsed_ms, "at": self.at,
        }


def make_summary(
    batch: str,
    states: Sequence[str],
    issues: Sequence[Issue],
    elapsed_ms: int,
) -> RunSummary:
    counts = dict(Counter(states))
    breakdown = dict(Counter(i.code for i in issues))
    return RunSummary(
        batch=batch, processed=len(states), state_counts=counts,
        failed=len(issues), error_breakdown=breakdown, elapsed_ms=elapsed_ms,
        at=datetime.now(timezone.utc).isoformat(),
    )


def write_json_line(summary: RunSummary, log_dir: str | Path) -> Path:
    """每次运行落一条 JSON 行日志到 round 根 logs/ 目录。"""
    d = Path(log_dir)
    d.mkdir(parents=True, exist_ok=True)
    p = d / "run-summary.jsonl"
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(summary.to_dict(), ensure_ascii=False) + "\n")
    return p


def assert_error_codes_covered(used: Sequence[str]) -> list[str]:
    """返回代码中出现但字典未覆盖的码（应为空）。"""
    dictionary = error_code_dictionary()
    return sorted({c for c in used if c not in dictionary})
