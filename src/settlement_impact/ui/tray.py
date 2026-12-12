"""托盘常驻：QSystemTrayIcon + 待核实科室数角标 + 右键菜单。

右键菜单：打开主窗口 / 立即重跑 / 退出。托盘图标走 Lucide SVG 资源，不用 emoji。
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .skeleton import load_window_icon


class TrayController:
    """托盘控制器：把托盘图标与三个动作绑定。"""

    def __init__(
        self,
        on_open: Callable[[], None],
        on_rerun: Callable[[], None],
        on_quit: Callable[[], None],
        icon: QIcon | None = None,
    ) -> None:
        self.tray = QSystemTrayIcon(icon or load_window_icon())
        self.tray.setToolTip("医保清算科室影响分析系统（托盘常驻）")
        menu = QMenu()
        self.open_action = menu.addAction("打开主窗口")
        self.rerun_action = menu.addAction("立即重跑")
        self.quit_action = menu.addAction("退出")
        self.tray.setContextMenu(menu)
        self.open_action.triggered.connect(on_open)
        self.rerun_action.triggered.connect(on_rerun)
        self.quit_action.triggered.connect(on_quit)
        self._pending = 0

    def show(self) -> None:
        self.tray.show()

    def set_pending_count(self, n: int) -> str:
        """更新角标（待核实科室数）与悬浮提示。"""
        self._pending = max(0, int(n))
        tip = f"医保清算科室影响分析系统｜待核实 {self._pending} 项"
        self.tray.setToolTip(tip)
        return tip

    def pending_count(self) -> int:
        return self._pending
