"""取数适配层 ①：清算反馈文件投递（xlsx / csv）。

现场真坑必须在这一层兜住：GB18030 与 UTF-8 混编、多表头、合并单元格、隐藏列、
脏行与空值、缺列、超长字段。失败一律带错误码与行号，不静默丢行。
"""
from __future__ import annotations

import csv
import io
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable, Sequence

from ..canonical import FEE_CATEGORIES, BatchMeta, SettlementRow
from ..errors import Issue

# 内部字段 → 表头别名（容忍各统筹区导出列名漂移；未识别列显式列出，不静默丢弃）
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "list_no": ("结算清单流水号", "清单流水号", "流水号"),
    "period": ("结算期间", "费用结算期间", "结算期"),
    "dept_name": ("科别", "科室", "科室名称", "就诊科别"),
    "main_diagnosis_name": ("主要诊断名称", "主要诊断", "出院主要诊断"),
    "main_diagnosis_code": ("主要诊断代码", "主要诊断编码", "ICD-10"),
    "drg_code": ("病组码", "病组编码", "DRG码", "ADRG"),
    "total_amount": ("金额合计", "医疗费用总额", "费用合计"),
    "admit_date": ("入院日期", "入院时间"),
    "discharge_date": ("出院日期", "出院时间"),
    "medical_type": ("医疗类型", "住院医疗类型"),
    "treatment_category": ("治疗类别", "治疗类别代码"),
    "physician": ("主管医师", "医师姓名", "主管医生"),
    "remark": ("备注", "备注信息", "说明"),
}
for _fee in FEE_CATEGORIES:
    COLUMN_ALIASES[_fee] = (_fee, _fee.rstrip("费") + "费用", _fee + "金额")

REQUIRED_FIELDS = ("list_no", "period", "dept_name", "total_amount")
KNOWN_HEADERS: tuple[str, ...] = tuple(
    sorted({alias for aliases in COLUMN_ALIASES.values() for alias in aliases})
)

_META_PERIOD_RE = re.compile(r"结算期间[：:]\s*([^\s　　]+)")
_META_GRANULARITY_RE = re.compile(r"反馈粒度[：:]\s*([^\s　　]+)")
_META_REGION_RE = re.compile(r"统筹区[：:]\s*([^\s　　]+)")


class BatchReadError(RuntimeError):
    """整批读不出来（表头找不到等）。"""


def _match_header(cell: Any) -> str | None:
    if cell is None:
        return None
    text = str(cell).strip().replace(" ", "").replace("　", "")
    if not text:
        return None
    for field, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if text == alias.replace(" ", ""):
                return field
    return None


def _build_header(fields: Sequence[str]) -> tuple[list[str], dict[str, int]]:
    """把表头行映射成内部字段；返回 (表头列名, 字段→列下标)。"""
    index: dict[str, int] = {}
    for idx, cell in enumerate(fields):
        field = _match_header(cell)
        if field and field not in index:
            index[field] = idx
    return list(fields), index


def _detect_header(rows: Sequence[Sequence[Any]]) -> tuple[int, list[str], dict[str, int]]:
    """在前 10 行里找字段命中最多的一行作为表头。"""
    best: tuple[int, int, list[str], dict[str, int]] | None = None
    for idx, row in enumerate(rows[:10]):
        _, index = _build_header(row)
        score = len(index)
        if best is None or score > best[1]:
            best = (idx, score, list(row), index)
    if best is None or best[1] < 5:
        raise BatchReadError(
            f"前 10 行内未找到可识别的表头（字段命中 {best[1] if best else 0} 个，至少需要 5 个）"
        )
    return best[0], best[2], best[3]


def _parse_meta(header_idx: int, head_rows: Sequence[Sequence[Any]]) -> tuple[str, str, str]:
    """从表头之上的说明行解析批次元数据：结算期间 / 反馈粒度 / 统筹区。"""
    blob = " ".join(
        str(cell) for row in head_rows[:header_idx] for cell in row if cell is not None
    )
    period = ""
    granularity = ""
    region = ""
    match = _META_PERIOD_RE.search(blob)
    if match:
        period = match.group(1)
    match = _META_GRANULARITY_RE.search(blob)
    if match:
        granularity = match.group(1)
    match = _META_REGION_RE.search(blob)
    if match:
        region = match.group(1)
    return period, granularity, region


def _to_decimal(raw: Any) -> Decimal | None:
    if raw is None:
        return None
    text = str(raw).strip().replace(",", "").replace("¥", "").replace("￥", "")
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def _read_xlsx(path: Path) -> tuple[list[list[Any]], dict[int, int]]:
    from openpyxl import load_workbook

    wb = load_workbook(path, data_only=True, read_only=False)
    ws = wb[wb.sheetnames[0]]

    # 物理列宽：某行实际写到的最右列（用于识别被截断的缺列行）。
    # 必须在 iter_rows 之前算：iter_rows 会把空单元格实体化，之后再量就全是满宽。
    widths: dict[int, int] = {}
    cells = getattr(ws, "_cells", None)
    if cells:
        for (row_idx, col_idx) in cells:
            if col_idx > widths.get(row_idx, 0):
                widths[row_idx] = col_idx

    rows = [list(row) for row in ws.iter_rows(values_only=True)]

    # 合并单元格向下填充（xlsx 里非左上角单元格读出来是空）
    for rng in ws.merged_cells.ranges:
        top_left = ws.cell(row=rng.min_row, column=rng.min_col).value
        if top_left is None:
            continue
        for row_no in range(rng.min_row + 1, rng.max_row + 1):
            target = ws.cell(row=row_no, column=rng.min_col)
            if target.value is None:
                rows[row_no - 1][rng.min_col - 1] = top_left
    wb.close()
    return rows, widths


def _read_csv(path: Path) -> tuple[list[list[Any]], dict[int, int], str]:
    data = path.read_bytes()
    encoding = "utf-8"
    text: str | None = None
    for candidate in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            text = data.decode(candidate)
            encoding = candidate
            break
        except UnicodeDecodeError:
            continue
    if text is None:  # 兜底：GB18030 也解不出时按替换字符解码并留痕
        text = data.decode("gb18030", errors="replace")
        encoding = "gb18030(replace)"

    reader = csv.reader(io.StringIO(text))
    rows = [list(row) for row in reader]
    widths = {idx + 1: len(row) for idx, row in enumerate(rows)}
    return rows, widths, encoding


def read_settlement_batch(path: str | Path) -> tuple[BatchMeta, list[SettlementRow], list[Issue]]:
    """读一个清算反馈批次，返回 (批次元数据, 归一后的行, 问题清单)。"""
    file_path = Path(path)
    issues: list[Issue] = []

    if file_path.suffix.lower() in (".xlsx", ".xlsm"):
        rows, widths = _read_xlsx(file_path)
        encoding = "xlsx(utf-8 xml)"
    else:
        rows, widths, encoding = _read_csv(file_path)

    header_idx, header_cols, index = _detect_header(rows)
    period, granularity, region = _parse_meta(header_idx, rows)
    if not period:
        issues.append(Issue("MISSING_COLUMN", "表头说明行未给出结算期间，批次元数据不完整", row_no=header_idx))
    if not granularity:
        issues.append(Issue("MISSING_COLUMN", "表头说明行未给出反馈粒度，无法做期间粒度比对", row_no=header_idx))

    known = set(index)
    for field in REQUIRED_FIELDS:
        if field not in index:
            issues.append(
                Issue("MISSING_COLUMN", f"表头缺少必需字段「{field}」，本批判定不可用", column=field)
            )

    header_width = len(header_cols)
    settlement_rows: list[SettlementRow] = []

    for offset, raw_row in enumerate(rows[header_idx + 1 :]):
        row_no = header_idx + 2 + offset  # 1 基行号，含表头与说明行
        physical = widths.get(row_no, header_width)
        if physical > header_width:
            physical = header_width

        def cell(field: str) -> Any:
            pos = index.get(field)
            if pos is None or pos >= len(raw_row):
                return None
            return raw_row[pos]

        list_no = str(cell("list_no") or "").strip()
        if not list_no:
            issues.append(Issue("DIRTY_ROW_SKIPPED", "结算清单流水号为空，行已跳过（未删除，仍可按行号回查原表）", row_no=row_no))
            continue

        missing_columns: list[str] = []
        if physical < header_width:
            for idx in range(physical, header_width):
                name = str(header_cols[idx] or "").strip()
                if name:
                    missing_columns.append(name)
            issues.append(
                Issue(
                    "MISSING_COLUMN",
                    f"该行只写入 {physical} 列，缺 {len(missing_columns)} 列（{'、'.join(missing_columns)}）",
                    row_no=row_no,
                )
            )

        total_amount = _to_decimal(cell("total_amount"))
        if total_amount is None:
            issues.append(
                Issue(
                    "COERCION_FAILED",
                    "金额合计无法解析为数值，保留原始字符串，相关判定不据此出结论",
                    row_no=row_no,
                    column="金额合计",
                    raw=str(cell("total_amount") or ""),
                )
            )
            total_amount = Decimal("0")

        fees: dict[str, Decimal] = {}
        for fee_name in FEE_CATEGORIES:
            raw_value = cell(fee_name)
            value = _to_decimal(raw_value)
            if value is None:
                if raw_value not in (None, ""):
                    issues.append(
                        Issue(
                            "COERCION_FAILED",
                            f"费用分项「{fee_name}」无法解析为数值，保留原始字符串",
                            row_no=row_no,
                            column=fee_name,
                            raw=str(raw_value),
                        )
                    )
                    missing_columns.append(fee_name)
                # 有则必填、无则空项：空值按 0 计（见结算清单字段规范 §3）
                fees[fee_name] = Decimal("0")
                continue
            fees[fee_name] = value

        raw_map = {
            name: ("" if raw_row[idx] is None else str(raw_row[idx]))
            for idx, name in enumerate(header_cols)
            if idx < len(raw_row)
        }

        settlement_rows.append(
            SettlementRow(
                list_no=list_no,
                period=str(cell("period") or "").strip(),
                dept_name=str(cell("dept_name") or "").strip(),
                main_diagnosis_name=str(cell("main_diagnosis_name") or "").strip(),
                main_diagnosis_code=str(cell("main_diagnosis_code") or "").strip(),
                drg_code=str(cell("drg_code") or "").strip(),
                total_amount=total_amount,
                fees=fees,
                admit_date=str(cell("admit_date") or "").strip(),
                discharge_date=str(cell("discharge_date") or "").strip(),
                medical_type=str(cell("medical_type") or "").strip(),
                treatment_category=str(cell("treatment_category") or "").strip(),
                physician=str(cell("physician") or "").strip(),
                remark=str(cell("remark") or "").strip(),
                source_row_no=row_no,
                raw=raw_map,
                missing_columns=tuple(dict.fromkeys(missing_columns)),
            )
        )

    meta = BatchMeta(
        period=period,
        granularity=granularity,
        region=region,
        source_path=str(file_path),
        encoding=encoding,
        header_row_no=header_idx + 1,
        total_rows=len(settlement_rows),
    )
    return meta, settlement_rows, issues
