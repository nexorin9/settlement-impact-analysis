"""院内成本侧（HRP 只读视图口径）的读取。

**形态说明**：权威取数形态是 HRP 只读视图（postgresql+asyncpg，SELECT-only 强校验，
凭据全部来自环境变量）。本模块当前提供的是**同一内部结构的本地导出快照读取**，
用于竖切阶段在没有院内库连接时把成本侧数据接进主路径；
只读视图适配器落地后，两者产出同一个 `CostRow` 结构，走同一条 conformance 对拍。
"""
from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Sequence

from ..canonical import CostRow
from ..errors import Issue

COST_COLUMNS = (
    "结算期间", "科室编码", "科室名称", "会计科目编码", "科目名称", "发生额",
    "成本凭证号", "病组码", "口径版本",
)


def _to_decimal(raw: str) -> Decimal | None:
    text = (raw or "").strip().replace(",", "")
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def read_cost_rows(path: str | Path) -> tuple[list[CostRow], list[Issue]]:
    """读院内成本侧导出，返回 (成本行, 问题清单)。"""
    file_path = Path(path)
    issues: list[Issue] = []
    rows: list[CostRow] = []

    data = file_path.read_bytes()
    encoding = "utf-8"
    text: str | None = None
    for candidate in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            text = data.decode(candidate)
            encoding = candidate
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = data.decode("gb18030", errors="replace")
        encoding = "gb18030(replace)"

    reader = csv.reader(text.splitlines())
    try:
        header = next(reader)
    except StopIteration:
        return rows, issues

    index = {name.strip(): pos for pos, name in enumerate(header)}
    missing = [name for name in COST_COLUMNS if name not in index]
    if missing:
        issues.append(Issue("MISSING_COLUMN", f"成本侧导出缺列：{'、'.join(missing)}"))

    for row_no, raw_row in enumerate(reader, start=2):
        if not raw_row or not any(str(v).strip() for v in raw_row):
            issues.append(Issue("DIRTY_ROW_SKIPPED", "成本侧空行已跳过", row_no=row_no))
            continue

        def cell(name: str) -> str:
            pos = index.get(name)
            if pos is None or pos >= len(raw_row):
                return ""
            return str(raw_row[pos]).strip()

        amount = _to_decimal(cell("发生额"))
        if amount is None:
            issues.append(
                Issue("COERCION_FAILED", "发生额无法解析为数值，该行不计入成本小计",
                      row_no=row_no, column="发生额", raw=cell("发生额"))
            )
            continue
        rows.append(
            CostRow(
                period=cell("结算期间"),
                dept_code=cell("科室编码"),
                dept_name=cell("科室名称"),
                account_code=cell("会计科目编码"),
                account_name=cell("科目名称"),
                amount=amount,
                voucher_no=cell("成本凭证号"),
                drg_code=cell("病组码"),
                caliber_version=cell("口径版本"),
                source_row_no=row_no,
            )
        )
    return rows, issues


def index_by_dept_period_drg(rows: Sequence[CostRow]) -> dict[tuple[str, str, str], list[CostRow]]:
    """按 (结算期间, 科室名称, 病组码) 建索引，供成本侧锚点定位。

    权威的科别↔HRP 科室编码桥接字典落地后，键位改为科室编码；
    当前以科室名称直连，属竖切阶段的临时口径，已在缺口说明中标注。
    """
    index: dict[tuple[str, str, str], list[CostRow]] = {}
    for row in rows:
        index.setdefault((row.period, row.dept_name, row.drg_code), []).append(row)
    return index
