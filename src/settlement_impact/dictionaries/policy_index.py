"""制度条款索引：制度文件 → 条款号 + 文号 + 原文 + 适用范围。

R2 / R8 引用制度条款原文；院内医保管理办法、违规负面清单、DRG/DIP 实施方案散在
多文件。本模块解析成可检索条款索引，每条含条款号 / 文号 / 原文摘录 / 适用范围 /
生效期 / 版本，作为三处锚点中的第三处。
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from ..canonical import PolicyClause


@dataclass
class ParseReport:
    clauses: list[PolicyClause] = field(default_factory=list)
    failures: list[tuple[str, int, str]] = field(default_factory=list)  # (文件, 行号, 原因)

    def summary(self) -> str:
        return f"解析 {len(self.clauses)} 条，失败 {len(self.failures)} 条"


def parse_policy_csv(path: str | Path) -> ParseReport:
    """读院内投递的 CSV 制度文件，按行拆条款，保留文号与条款号。"""
    p = Path(path)
    report = ParseReport()
    with p.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames or []
        required = ("条款号", "文号", "原文")
        missing = [c for c in required if c not in header]
        if missing:
            report.failures.append((p.name, 0, f"缺列 {'、'.join(missing)}"))
            return report
        for row_no, row in enumerate(reader, start=2):
            clause_no = (row.get("条款号") or "").strip()
            doc_no = (row.get("文号") or "").strip()
            text = (row.get("原文") or "").strip()
            if not (clause_no and doc_no and text):
                report.failures.append((p.name, row_no, "条款号/文号/原文任一为空，记 POLICY_PARSE_FAILED"))
                continue
            report.clauses.append(PolicyClause(
                clause_no=clause_no, doc_no=doc_no,
                title=(row.get("标题") or "").strip() or doc_no,
                text=text,
                scope=(row.get("适用范围") or "全科室").strip(),
                effective_from=(row.get("生效期") or "").strip(),
                version=(row.get("版本") or "v1").strip(),
                source_file=f"{p.name}:{row_no}",
            ))
    return report


def build_index(directory: str | Path) -> tuple[list[PolicyClause], ParseReport]:
    """读整个制度投递目录，合并条款索引与解析失败清单。"""
    d = Path(directory)
    all_clauses: list[PolicyClause] = []
    merged = ParseReport()
    for f in sorted(d.glob("*.csv")) if d.exists() else []:
        rep = parse_policy_csv(f)
        all_clauses.extend(rep.clauses)
        merged.failures.extend(rep.failures)
    merged.clauses = all_clauses
    return all_clauses, merged


def search(
    clauses: list[PolicyClause],
    keyword: str = "",
    scope: str = "",
) -> list[PolicyClause]:
    """按关键词与适用范围召回候选条款。"""
    out: list[PolicyClause] = []
    for c in clauses:
        if keyword and keyword not in c.text and keyword not in c.title and keyword not in c.clause_no:
            continue
        if scope and scope != "全科室" and scope not in c.scope and "全科室" not in c.scope:
            continue
        out.append(c)
    return out
