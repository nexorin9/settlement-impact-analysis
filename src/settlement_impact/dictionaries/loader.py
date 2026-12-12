"""院内维护表加载：容忍一表一版的列名漂移，未识别列显式列出不静默丢弃。"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .schema import DictEntry

# 列名语义映射：一个逻辑字段可对应多种院内表头写法
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "mapping_kind": ("mapping_kind", "映射类型", "字典类型"),
    "source_value": ("source_value", "清单取值", "源值", "科别", "费用类别"),
    "target_value": ("target_value", "目标编码", "HRP科室编码", "会计科目编码", "目标值"),
    "version": ("version", "版本", "口径版本"),
    "effective_from": ("effective_from", "生效期", "生效日期"),
    "basis_status": ("basis_status", "依据状态", "依据强度"),
    "source_file": ("source_file", "来源文件"),
}
REQUIRED_LOGICAL = ("mapping_kind", "source_value", "target_value")


@dataclass
class LoadReport:
    entries: list[DictEntry]
    unrecognized_columns: list[str]
    source_file: str

    def summary(self) -> str:
        unrec = "、".join(self.unrecognized_columns) if self.unrecognized_columns else "无"
        return f"载入 {len(self.entries)} 条映射；未识别列：{unrec}"


def _resolve_columns(header: list[str]) -> tuple[dict[str, str], list[str]]:
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for logical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in header and alias not in used:
                mapping[logical] = alias
                used.add(alias)
                break
    unrecognized = [h for h in header if h not in used]
    return mapping, unrecognized


def load_dict_csv(path: str | Path) -> LoadReport:
    """读一份院内维护 CSV。缺必需列抛 ValueError，未识别列进 report 不静默丢。"""
    p = Path(path)
    with p.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        header = list(reader.fieldnames or [])
    colmap, unrecognized = _resolve_columns(header)
    missing = [c for c in REQUIRED_LOGICAL if c not in colmap]
    if missing:
        raise ValueError(f"{p.name} 缺必需列：{'、'.join(missing)}（实际表头：{'、'.join(header)}）")

    entries: list[DictEntry] = []
    with p.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            def val(logical: str, default: str = "") -> str:
                col = colmap.get(logical)
                return (row.get(col, default) or "").strip() if col else default

            entries.append(DictEntry(
                mapping_kind=val("mapping_kind"),
                source_value=val("source_value"),
                target_value=val("target_value"),
                version=val("version", "v1"),
                effective_from=val("effective_from", ""),
                basis_status=val("basis_status", "inferred") or "inferred",
                source_file=p.name,
            ))
    return LoadReport(entries=entries, unrecognized_columns=unrecognized, source_file=p.name)


def load_dict_dir(directory: str | Path) -> LoadReport:
    """读整个院内维护目录（多份 CSV 合并），返回合并报告。"""
    d = Path(directory)
    all_entries: list[DictEntry] = []
    all_unrec: list[str] = []
    files = sorted(d.glob("*.csv")) if d.exists() else []
    for f in files:
        report = load_dict_csv(f)
        all_entries.extend(report.entries)
        all_unrec.extend(f"{f.name}:{c}" for c in report.unrecognized_columns)
    return LoadReport(entries=all_entries, unrecognized_columns=all_unrec, source_file=str(d))
