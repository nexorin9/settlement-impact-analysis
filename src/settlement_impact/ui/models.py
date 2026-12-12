"""差异清单表模型：QAbstractTableModel + 排序 + 分页（>200 行）+ CSV 导出。

核查类产品的主界面是表：粘性表头（QHeaderView）、数值右对齐 + tabular-nums、
空态提示。列序与导出契约（任务 44）一致。
"""
from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path
from typing import Any, Sequence

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from .skeleton import DIFFERENCE_TABLE_COLUMNS

PAGE_SIZE = 200  # 超过 200 行分页，不一次渲染

# 列角色：数值列右对齐
NUMERIC_COLUMNS = {2, 3}  # 差额 / 归因候选数（按 DIFFERENCE_TABLE_COLUMNS 索引适配）


class DifferenceTableModel(QAbstractTableModel):
    """承载差异清单的表格模型。

    data rows 为 dict 列表，列由 COLUMNS 定义；支持按列排序、分页与统计。
    """

    COLUMNS: tuple[str, ...] = DIFFERENCE_TABLE_COLUMNS

    def __init__(self, rows: Sequence[dict[str, Any]] | None = None, page_size: int = PAGE_SIZE) -> None:
        super().__init__()
        self._all_rows = [dict(r) for r in (rows or [])]
        self._page_size = page_size
        self._page = 0
        self._sort_col: int | None = None
        self._sort_desc = False

    # --- Qt 必须实现 ---
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        if parent.isValid():
            return 0
        start = self._page * self._page_size
        return max(0, min(self._page_size, len(self._all_rows) - start))

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):  # noqa: N802
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return self.COLUMNS[section] if 0 <= section < len(self.COLUMNS) else None
        return section + 1 + self._page * self._page_size

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None
        row = self._all_rows[self._page * self._page_size + index.row()]
        key = self.COLUMNS[index.column()]
        value = row.get(key, "")
        if role == Qt.DisplayRole:
            return str(value)
        if role == Qt.TextAlignmentRole and index.column() in NUMERIC_COLUMNS:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    # --- 排序 / 分页 / 导出 ---
    def sort(self, column: int, order: int = Qt.AscendingOrder) -> None:  # noqa: N802
        if not (0 <= column < len(self.COLUMNS)):
            return
        self._sort_col = column
        self._sort_desc = order == Qt.DescendingOrder
        key = self.COLUMNS[column]

        def sort_key(r: dict):
            v = r.get(key, "")
            if isinstance(v, (int, float, Decimal)):
                return (0, v)
            return (1, str(v))

        self.layoutAboutToBeChanged.emit()
        self._all_rows.sort(key=sort_key, reverse=self._sort_desc)
        self.layoutChanged.emit()

    def set_rows(self, rows: Sequence[dict[str, Any]]) -> None:
        self.beginResetModel()
        self._all_rows = [dict(r) for r in rows]
        self._page = 0
        self.endResetModel()

    def rows(self) -> list[dict[str, Any]]:
        return list(self._all_rows)

    @property
    def total_rows(self) -> int:
        return len(self._all_rows)

    @property
    def page_count(self) -> int:
        return max(1, (len(self._all_rows) + self._page_size - 1) // self._page_size)

    @property
    def page(self) -> int:
        return self._page

    def set_page(self, page: int) -> bool:
        if page < 0 or page >= self.page_count:
            return False
        self.beginResetModel()
        self._page = page
        self.endResetModel()
        return True

    def page_needs_pagination(self) -> bool:
        return len(self._all_rows) > self._page_size

    def export_csv(self, path: str | Path) -> Path:
        """导出全部行（非仅当前页），UTF-8 BOM。"""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(self.COLUMNS)
            for row in self._all_rows:
                w.writerow([row.get(c, "") for c in self.COLUMNS])
        return p

    def empty_message(self) -> str:
        return "把本期清算反馈放进 watch/settlement-inbox/<期间>/，即可刷出差异清单"
