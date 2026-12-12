"""主窗口装配：在骨架上接真实模块（摘要条 / 清单表 / 三栏 / 抽屉 / 主按钮）。

配置读取：启动时从环境变量读凭据位，缺配置时以错态提示条说明缺哪一项，不静默用默认值。
"""
from __future__ import annotations

from typing import Sequence

from PySide6.QtWidgets import QTableView

from ..config import AppConfig
from .actions import confirmed_count, update_primary_button
from .evidence_panel import anchors_from_finding, fill_evidence
from .models import DifferenceTableModel
from .skeleton import SkeletonWindow
from .speech_drawer import fill_speech
from .summary_bar import counts_from_rows, update_summary


class MainWindow(SkeletonWindow):
    """接上业务模块的主窗口。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.subtitle_label.setText("已接线 · 差异清单 / 依据三栏 / 回写闭环")
        self.config = AppConfig.from_env()
        self.table_model = DifferenceTableModel()
        self.table: QTableView = self.difference_panel.table
        self.table.setModel(self.table_model)
        self._rows: list[dict] = []
        self._selected: dict | None = None
        self.table.selectionModel().selectionChanged.connect(self._on_selection_changed)
        self.refresh_config_state()

    def refresh_config_state(self) -> None:
        """启动错态提示：缺配置时写清缺哪一项，不静默使用默认值。

        缺配置只影响依赖外部视图的分析动作，差异清单本身仍可见可查；
        因此提示单独占一行，不抢占差异清单的 ``error`` 态覆盖层。
        """
        missing = self.config.doctor()
        problems = [f"{grp}:{'、'.join(names)}" for grp, names in missing.items() if names]
        if problems:
            self.subtitle_label.setText(
                "缺配置：" + "；".join(problems) + "（见 .env.example）；差异清单可查，外部视图分析不可用"
            )
        else:
            self.subtitle_label.setText("已接线 · 差异清单 / 依据三栏 / 回写闭环")

    def load_rows(self, rows: Sequence[dict]) -> None:
        """装载差异清单并同步摘要条与主按钮。空清单给空态提示。"""
        self._rows = [dict(r) for r in rows]
        self.table_model.set_rows(self._rows)
        total, confirmed, pending, excluded = counts_from_rows(self._rows)
        update_summary(self.summary_bar, total, confirmed, pending, excluded)
        update_primary_button(self.action_bar, self._rows)
        self.set_panel_state("difference", "empty" if not self._rows else "default")
        if not self._rows:
            self._selected = None

    def _on_selection_changed(self, selected, deselected) -> None:
        indexes = self.table.selectionModel().selectedIndexes()
        if not indexes:
            return
        row = indexes[0].row()
        data = self.table_model.rows()
        base = row  # 单页内行号；跨页时加页码偏移
        if 0 <= base < len(data):
            self._selected = data[base]
            fill_evidence(self.evidence_panel, anchors_from_finding(self._selected))
            speeches = self._selected.get("speeches", [])
            verdict = self._selected.get("verdict")
            if speeches or verdict:
                fill_speech(self.speech_drawer, speeches, verdict)

    def confirm_and_writeback(self) -> int:
        """点击唯一主按钮：仅已确认条目进入回写队列，返回条目数。"""
        return confirmed_count(self._rows)

    def doctor_missing(self) -> dict[str, list[str]]:
        return self.config.doctor()
