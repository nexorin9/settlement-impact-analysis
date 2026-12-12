"""鲁棒 JSON 唯一入口：本地修复 → json_repair → 模型兜底修复。

源证据 github_ref/BettaFish/ReportEngine/utils/json_parser.py::RobustJSONParser
的 _apply_local_repairs / _fix_missing_commas / _balance_brackets /
_remove_trailing_commas / _attempt_json_repair / _attempt_llm_repair 修复链，原样保留语义。
仍失败抛 MODEL_JSON_UNPARSEABLE，不推进业务状态。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Callable

from .client import InvokeResult


class JsonUnparseableError(ValueError):
    code = "MODEL_JSON_UNPARSEABLE"


@dataclass
class ParseResult:
    value: object
    repaired: bool
    method: str  # raw | local | json_repair | llm


def _remove_trailing_commas(text: str) -> str:
    return re.sub(r",\s*([}\]])", r"\1", text)


def _fix_missing_commas(text: str) -> str:
    """在两个相邻的 JSON 值之间补缺失逗号（字符串值后紧跟引号或数字）。"""
    text = re.sub(r'(")\s*\n\s*(")', r'\1,\n\2', text)
    text = re.sub(r'(\d|\}|"|\])\s*\n\s*(")', r'\1,\n\2', text)
    return text


def _balance_brackets(text: str) -> str:
    """按栈配平花括号/方括号，忽略字符串内的括号。"""
    stack: list[str] = []
    in_str = False
    escaped = False
    pairs = {"]": "}", "}": "{"}  # 反向查
    out: list[str] = []
    opens = {"{": "}", "[": "]"}
    closes = {"}": "{", "]": "["}
    for ch in text:
        if in_str:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
        elif ch in opens:
            stack.append(opens[ch])
            out.append(ch)
        elif ch in closes:
            if stack and stack[-1] == closes[ch]:
                stack.pop()
                out.append(ch)
            # 多余的闭括号跳过
        else:
            out.append(ch)
    out.extend(reversed(stack))
    return "".join(out)


def _local_repairs(text: str) -> str:
    """依次尝试本地修复。"""
    fixed = text.strip()
    # 去掉代码块围栏
    fixed = re.sub(r"^```(?:json)?\s*|\s*```$", "", fixed).strip()
    fixed = _fix_missing_commas(fixed)
    fixed = _remove_trailing_commas(fixed)
    fixed = _balance_brackets(fixed)
    return fixed


def _try_json_repair(text: str) -> object | None:
    """可选依赖 json_repair；未安装时跳过。"""
    try:
        import json_repair  # type: ignore
    except ImportError:
        return None
    try:
        return json_repair.loads(text)
    except Exception:
        return None


class RobustJSONParser:
    """唯一 JSON 入口。"""

    def __init__(self, llm_repair: Callable[[str], str] | None = None):
        self.llm_repair = llm_repair

    def parse(self, raw: str) -> ParseResult:
        if not isinstance(raw, str):
            raise JsonUnparseableError("模型输出不是字符串")
        try:
            return ParseResult(json.loads(raw), False, "raw")
        except (ValueError, TypeError):
            pass

        fixed = _local_repairs(raw)
        try:
            return ParseResult(json.loads(fixed), True, "local")
        except (ValueError, TypeError):
            pass

        repaired = _try_json_repair(raw) or _try_json_repair(fixed)
        if repaired is not None:
            return ParseResult(repaired, True, "json_repair")

        if self.llm_repair is not None:
            try:
                second = self.llm_repair(raw)
                value = json.loads(_local_repairs(second))
                return ParseResult(value, True, "llm")
            except Exception:
                pass
        raise JsonUnparseableError("模型输出经本地修复 / json_repair / 模型兜底仍不可解析")


def parse_or_raise(raw: str, llm_repair: Callable[[str], str] | None = None) -> object:
    return RobustJSONParser(llm_repair=llm_repair).parse(raw).value
