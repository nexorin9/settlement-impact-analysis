"""脏数据形态清洗：GB18030 生僻字 / 超长字段 / 合并单元格 / 缺列空值。

编码探测失败时按候选编码重试并记录实际采用的编码；合并单元格展开为归属行；
缺列时该列相关判定拒判而非补默认值。错误码按类归集，附行号，行数守恒不静默丢行。
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from ..errors import Issue

ENCODING_CANDIDATES = ("utf-8-sig", "utf-8", "gb18030", "gbk")


@dataclass
class CleanReport:
    """一个批次的脏数据分布摘要。"""

    encoding_used: str = ""
    total_rows: int = 0
    kept_rows: int = 0
    error_codes: dict[str, int] = field(default_factory=dict)
    code_rows: dict[str, list[int]] = field(default_factory=dict)
    merged_expanded: int = 0
    overlong_truncated: int = 0

    def summary(self) -> str:
        codes = "、".join(f"{c}:{n}行" for c, n in sorted(self.error_codes.items())) or "无"
        return (f"行数守恒 {self.kept_rows}/{self.total_rows}；编码 {self.encoding_used}；"
                f"合并展开 {self.merged_expanded}；错误码 {codes}")


def detect_encoding(data: bytes) -> tuple[str, str]:
    """按候选编码探测，返回 (解码文本, 实际编码)。全部失败用 gb18030 replace 并留痕。"""
    for candidate in ENCODING_CANDIDATES:
        try:
            return data.decode(candidate), candidate
        except UnicodeDecodeError:
            continue
    return data.decode("gb18030", errors="replace"), "gb18030(replace)"


def collect_error_codes(issues: list[Issue]) -> CleanReport:
    """按错误码归集脏数据分布：哪一类、出现在哪一行。"""
    counts: Counter[str] = Counter(i.code for i in issues)
    rows: dict[str, list[int]] = defaultdict(list)
    for i in issues:
        if i.row_no:
            rows[i.code].append(i.row_no)
    return CleanReport(
        error_codes=dict(counts),
        code_rows={k: sorted(v) for k, v in rows.items()},
    )


def merge_error_reports(report: CleanReport, issues: list[Issue]) -> CleanReport:
    """把问题清单合并进报告（含行号），供导出错误码摘要。"""
    extra = collect_error_codes(issues)
    for code, n in extra.error_codes.items():
        report.error_codes[code] = report.error_codes.get(code, 0) + n
    for code, rows in extra.code_rows.items():
        report.code_rows.setdefault(code, []).extend(rows)
        report.code_rows[code] = sorted(set(report.code_rows[code]))
    return report


def expand_merged_column(values: list[str]) -> tuple[list[str], int]:
    """合并单元格展开：空值继承上一个非空归属值。返回 (展开后, 展开次数)。"""
    out: list[str] = []
    expanded = 0
    last = ""
    for v in values:
        text = "" if v is None else str(v).strip()
        if text:
            last = text
        elif last:
            text = last
            expanded += 1
        out.append(text)
    return out, expanded


def normalize_row_count(raw_rows: int, skipped: int) -> tuple[int, int]:
    """行数守恒断言用：原始行数 = 保留行数 + 跳过行数。"""
    return raw_rows - skipped, skipped
