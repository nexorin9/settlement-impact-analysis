"""主屏视觉骨架（灰度）。

这是桌面外壳的第一层：**只用令牌搭出容器与状态位，不接任何业务逻辑**。
目的是让后续每个功能任务（清单表、依据三栏、发言抽屉、回写队列）都有现成容器可填，
而不是最后才拼界面。

一屏一个主角：主角是**差异清单表**（左侧，占视觉权重最大），依据三栏在右侧、
发言抽屉在左下、**右下只有一个主按钮**。

七态（默认 / 悬停 / 按下 / 焦点可见 / 禁用 / 加载 / 空与错）在骨架层的落法：

- **悬停 / 按下 / 焦点可见 / 禁用**：由 ``design-system/theme.qss`` 的 QSS 伪状态承担
  （``QPushButton:hover`` / ``:pressed`` / ``:focus`` / ``:disabled`` 等）。
- **加载 / 空 / 错**：由 :class:`StateHost` 承载，状态写成 ``state-class`` 动态属性，
  QSS 侧按 ``role="state-host"`` 限定规则，程序侧可读、可机检。
- ``state-class`` 同时是**程序侧可读的状态镜像**：真实交互仍走伪状态，
  镜像存在的意义是让离屏截图与自动机检能核对「七态是否齐全、是否真被设置过」。

灰度原则：骨架里的一切内容都是占位（0 行、无真实科室名与金额），
不接判定内核、不接适配器、不触达真实业务状态。
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, Mapping, Optional, Sequence

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSplitter,
    QTableView,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from settlement_impact.ui import theme
from settlement_impact.ui.icons import load_icon, load_window_icon

__all__ = [
    "STATE_CLASSES",
    "SEVEN_STATE_SLOTS",
    "SUMMARY_METRICS",
    "DIFFERENCE_TABLE_COLUMNS",
    "EVIDENCE_COLUMNS",
    "PRIMARY_ACTION_TEXT",
    "STATE_TEXTS",
    "PlaceholderTableModel",
    "StateHost",
    "SummaryBar",
    "DifferenceListPanel",
    "EvidencePanel",
    "SpeechDrawer",
    "ActionBar",
    "SkeletonWindow",
]

#: 七态的类名。空与错是同一槽位（「空与错」）的两个具体类：
#: 空态给下一步动作，错态写清哪一步失败、影响了哪几条。
STATE_CLASSES: Dict[str, str] = {
    "default": "state-default",
    "hover": "state-hover",
    "pressed": "state-pressed",
    "focus": "state-focus",
    "disabled": "state-disabled",
    "loading": "state-loading",
    "empty": "state-empty",
    "error": "state-error",
}

#: 手册口径的七个槽位（空与错合并为一槽），供机检核对「七态齐全」。
SEVEN_STATE_SLOTS: tuple[str, ...] = (
    "default",
    "hover",
    "pressed",
    "focus",
    "disabled",
    "loading",
    "empty-or-error",
)

#: 顶部摘要条四个数（与经营分析会材料的统计口径一致）。
SUMMARY_METRICS: tuple[str, ...] = ("合计差额（元）", "已确认", "待核实", "已排除")

#: 差异清单表的列（骨架期占位；正式导出契约在收尾任务固化）。
DIFFERENCE_TABLE_COLUMNS: tuple[str, ...] = (
    "科室",
    "结算期间",
    "差额（元）",
    "归因候选数",
    "状态",
)

#: 依据三栏（左：结算清单原始行；中：院内成本表对应行；右：制度条款原文）。
EVIDENCE_COLUMNS: tuple[str, ...] = (
    "结算清单原始行",
    "院内成本表对应行",
    "制度条款原文",
)

#: 唯一的主动作。确认条目为 0 时呈禁用态并给出禁用原因。
PRIMARY_ACTION_TEXT = "确认并回写待办"

#: 各状态下的占位文案。骨架期是固定文案，业务任务再按真实情况改写。
STATE_TEXTS: Dict[str, str] = {
    "loading": "正在按财务口径查 HRP 成本视图 ……",
    "empty": "还没有待分析的批次。把本期清算反馈放进 watch/settlement-inbox/<期间>/，托盘会自动接住。",
    "error": "只读视图连不上：连接被拒绝（凭据未配置或视图不可用）。本批相关差异缺院内成本侧依据，"
    "已标为「待核实」，未推进任何状态。",
    "disabled": "当前不可用：需要先完成上一步。",
}


@lru_cache(maxsize=1)
def _tokens() -> Mapping[str, Mapping[str, Any]]:
    return theme.flatten_tokens(theme.load_tokens())


def token(path: str, default: Any = None) -> Any:
    """按点分路径取令牌值（骨架里的所有尺寸都走这里，不写死像素）。"""
    return theme.token_value(_tokens(), path, default)


def px(path: str, default: int = 0) -> int:
    """取一个 ``xxpx`` 型令牌并折成整数。"""
    raw = token(path)
    if raw is None:
        return default
    text = str(raw).strip()
    if text.endswith("px"):
        text = text[:-2]
    try:
        return int(float(text))
    except ValueError:
        return default


def _label(text: str, **props: Any) -> QLabel:
    """建一个带动态属性的标签（样式全部由 QSS 按属性选择器承担）。"""
    label = QLabel(text)
    for key, value in props.items():
        label.setProperty(key, value)
    return label


def _styled(widget: QWidget) -> QWidget:
    """让 QSS 的 ``background-color`` / ``border`` 真正落到自定义控件上。

    Qt 只会给内置控件（QLabel、QFrame 等）自带样式背景；自定义 QWidget 子类
    必须显式打开 ``WA_StyledBackground``，否则样式表里的底色与边框会被静默丢弃
    （表现为「规则写了但界面没变」）。
    """
    widget.setAttribute(Qt.WA_StyledBackground, True)
    return widget


class PlaceholderTableModel(QAbstractTableModel):
    """差异清单的占位模型：只有列头，没有业务数据。

    真正的表格模型在后续任务接入（差异行、排序、分页、CSV 导出）；
    骨架期只保留列契约，让表头先立住。
    """

    def __init__(self, columns: Sequence[str] = DIFFERENCE_TABLE_COLUMNS) -> None:
        super().__init__()
        self._columns = tuple(columns)

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802 - Qt 命名
        return 0

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802 - Qt 命名
        return len(self._columns)

    def headerData(self, section, orientation, role=Qt.DisplayRole):  # noqa: N802 - Qt 命名
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self._columns[section]
        return None


class StateHost(QWidget):
    """带状态位的容器。

    状态写在 ``state-class`` 动态属性上，样式由 ``theme.qss`` 中
    ``QWidget[role="state-host"][state-class="..."]`` 承担；
    加载 / 空 / 错三态另有一块覆盖层文案，写清「正在做什么」「下一步做什么」
    或「哪一步失败、影响了哪几条」。
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        _styled(self)
        self.setProperty("role", "state-host")
        self.setProperty("state-class", STATE_CLASSES["default"])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(px("space.2"))

        self.content = _styled(QWidget(self))
        self.content.setProperty("role", "state-host-content")
        content_layout = QVBoxLayout(self.content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        layout.addWidget(self.content, 1)

        self.overlay = _label("", state="loading")
        self.overlay.setWordWrap(True)
        self.overlay.setVisible(False)
        layout.addWidget(self.overlay, 0)

        self._state = "default"

    def set_state(self, state: str) -> None:
        """切换状态；状态名必须在 :data:`STATE_CLASSES` 内。"""
        if state not in STATE_CLASSES:
            raise ValueError(f"未知状态：{state}；可用状态 {sorted(STATE_CLASSES)}")
        self._state = state
        self.setProperty("state-class", STATE_CLASSES[state])
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

        text = STATE_TEXTS.get(state, "")
        self.overlay.setText(text)
        self.overlay.setProperty("state", state if state in ("loading", "empty", "error") else "loading")
        self.overlay.setVisible(bool(text))
        self.overlay.style().unpolish(self.overlay)
        self.overlay.style().polish(self.overlay)
        self.content.setVisible(not text)

    def state(self) -> str:
        """返回当前状态名。"""
        return self._state

    def state_class(self) -> str:
        """返回当前状态的类名（与 QSS 选择器一致）。"""
        return STATE_CLASSES[self._state]


class SummaryBar(QWidget):
    """顶部摘要条：四个数（合计差额 / 已确认 / 待核实 / 已排除）。

    骨架期数值全是占位，后续任务接真实计数；数字走 tabular-nums 等宽对齐。
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        _styled(self)
        self.setProperty("role", "summary-bar")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(px("space.4"), px("space.3"), px("space.4"), px("space.3"))
        layout.setSpacing(px("space.8"))

        self.values: Dict[str, QLabel] = {}
        for caption in SUMMARY_METRICS:
            box = QVBoxLayout()
            box.setSpacing(px("space.1", 2))
            box.addWidget(_label(caption, role="caption"))
            value = _label("—", role="numeric")
            self.values[caption] = value
            box.addWidget(value)
            layout.addLayout(box)

        layout.addStretch(1)


class DifferenceListPanel(QWidget):
    """差异清单表位 —— 一屏主角的容器。

    骨架期只有列头与筛选位，没有数据行；表模型由后续任务接入。
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        _styled(self)
        self.setProperty("role", "card")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(px("space.4"), px("space.3"), px("space.4"), px("space.3"))
        layout.setSpacing(px("space.3"))

        header = QHBoxLayout()
        header.setSpacing(px("space.2"))
        header.addWidget(_label("本期差异清单", role="section"))
        header.addWidget(_label("按科室汇总 · 每条差异带三处依据锚点", role="caption"))
        header.addStretch(1)
        layout.addLayout(header)

        filters = QHBoxLayout()
        filters.setSpacing(px("space.2"))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("按科室或病组码筛选")
        self.filter_edit.setClearButtonEnabled(True)
        filters.addWidget(self.filter_edit, 1)

        self.status_filter = QComboBox()
        self.status_filter.addItems(["全部状态", "可判定-差异", "可判定-一致", "待核实", "应排除"])
        filters.addWidget(self.status_filter)
        layout.addLayout(filters)

        self.state_host = StateHost(self)
        self.table = QTableView(self.state_host.content)
        self.table.setModel(PlaceholderTableModel())
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setSelectionMode(QTableView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setDefaultSectionSize(px("size.row"))
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(False)
        self.table.setMinimumHeight(px("size.row") * 6)
        self.state_host.content.layout().addWidget(self.table)
        layout.addWidget(self.state_host, 1)


class EvidencePanel(QWidget):
    """依据三栏位：结算清单原始行 / 院内成本表对应行 / 制度条款原文。

    三栏并排是本产品一眼认得出的那一下；骨架期每栏只有标题与空位提示，
    真实内容（行号、条款原文、文号）由后续任务填充。
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        _styled(self)
        self.setProperty("role", "evidence-panel")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(px("space.4"), px("space.3"), px("space.4"), px("space.3"))
        layout.setSpacing(px("space.3"))

        header = QHBoxLayout()
        header.setSpacing(px("space.2"))
        header.addWidget(_label("依据三栏", role="section"))
        header.addWidget(_label("选中左侧一行后滑出", role="caption"))
        header.addStretch(1)
        self.expand_button = QToolButton()
        self.expand_button.setIcon(load_icon("expand", size="size.icon", color="color.foreground-muted"))
        self.expand_button.setToolTip("展开 / 收起依据三栏")
        self.expand_button.setAccessibleName("展开或收起依据三栏")
        header.addWidget(self.expand_button)
        layout.addLayout(header)

        self.state_host = StateHost(self)
        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(px("space.3"))

        self.columns: list[QWidget] = []
        for title in EVIDENCE_COLUMNS:
            column = _styled(QWidget())
            column.setProperty("role", "card")
            column_layout = QVBoxLayout(column)
            column_layout.setContentsMargins(px("space.3"), px("space.2"), px("space.3"), px("space.2"))
            column_layout.setSpacing(px("space.2"))
            column_layout.addWidget(_label(title, role="caption"))
            column_layout.addWidget(_label("（待选中差异行）", state="empty"))
            column_layout.addStretch(1)
            columns.addWidget(column, 1)
            self.columns.append(column)

        self.state_host.content.layout().addLayout(columns)
        layout.addWidget(self.state_host, 1)


class SpeechDrawer(QWidget):
    """可折叠发言抽屉位：默认收起，只露出最后一句与说话人。

    三位口径分析员与主持人的发言记录在这里回看；骨架期是占位。
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        _styled(self)
        self.setProperty("role", "speech-drawer")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(px("space.4"), px("space.2"), px("space.4"), px("space.2"))
        layout.setSpacing(px("space.2"))

        header = QHBoxLayout()
        header.setSpacing(px("space.2"))
        self.toggle_button = QToolButton()
        self.toggle_button.setIcon(load_icon("collapse", size="size.icon", color="color.foreground-muted"))
        self.toggle_button.setToolTip("展开 / 收起发言记录")
        self.toggle_button.setAccessibleName("展开或收起发言记录")
        header.addWidget(self.toggle_button)
        header.addWidget(_label("三位分析员的发言记录", role="caption"))
        header.addStretch(1)
        self.last_speech = _label("（暂无发言）", role="caption")
        header.addWidget(self.last_speech)
        layout.addLayout(header)

        self.state_host = StateHost(self)
        self.state_host.overlay.setText(STATE_TEXTS["empty"])
        layout.addWidget(self.state_host, 0)

        self._expanded = False
        self.state_host.setVisible(False)
        self.toggle_button.clicked.connect(self.toggle)

    def set_expanded(self, expanded: bool) -> None:
        """展开或收起抽屉。"""
        self._expanded = bool(expanded)
        self.state_host.setVisible(self._expanded)
        self.toggle_button.setChecked(self._expanded)

    def toggle(self) -> None:
        """切换展开状态。"""
        self.set_expanded(not self._expanded)

    def is_expanded(self) -> bool:
        """返回当前是否展开。"""
        return self._expanded


class ActionBar(QWidget):
    """右下动作条：一个主按钮 + 两个幽灵按钮。

    「一屏一个主角」在按钮上的落法：**主色按钮全屏只有一个**，
    其余动作一律幽灵样式，不与主按钮争视觉权重。
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        _styled(self)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, px("space.2"), 0, 0)
        layout.setSpacing(px("space.2"))
        layout.addStretch(1)

        self.rerun_button = QPushButton("重新运行分析")
        self.rerun_button.setIcon(load_icon("refresh", size="size.icon", color="color.foreground-muted"))
        self.rerun_button.setProperty("variant", "ghost")
        layout.addWidget(self.rerun_button)

        self.export_button = QPushButton("导出差异清单")
        self.export_button.setIcon(load_icon("export", size="size.icon", color="color.foreground-muted"))
        self.export_button.setProperty("variant", "ghost")
        layout.addWidget(self.export_button)

        self.primary_button = QPushButton(PRIMARY_ACTION_TEXT)
        self.primary_button.setIcon(load_icon("confirm", size="size.icon", color="color.on-primary"))
        self.primary_button.setProperty("variant", "primary")
        self.primary_button.setEnabled(False)
        self.primary_button.setToolTip("已确认条目为 0 条，暂无可回写的待办")
        layout.addWidget(self.primary_button)


class _RatioSplitter(QSplitter):
    """按固定比例分配两侧宽度的分隔条。

    差异清单是主角，默认占六成宽度；用户拖过分隔条之后不再自动重排
    （避免把人手调好的比例又拨回去）。
    """

    def __init__(self, ratio: float, parent: Optional[QWidget] = None) -> None:
        super().__init__(Qt.Horizontal, parent)
        self._ratio = float(ratio)
        self._adjusted = False
        self.splitterMoved.connect(self._on_splitter_moved)

    def _on_splitter_moved(self, *args: Any) -> None:
        self._adjusted = True

    def resizeEvent(self, event: Any) -> None:  # noqa: N802 - Qt 命名
        super().resizeEvent(event)
        if self._adjusted:
            return
        total = self.width()
        if total <= 0:
            return
        left = int(total * self._ratio)
        self.setSizes([left, total - left])


class SkeletonWindow(QMainWindow):
    """主屏灰度骨架窗口。

    组装顺序即一屏的阅读顺序：标题 → 摘要条 → 差异清单（主角）| 依据三栏 →
    发言抽屉 → 动作条。骨架期不接任何业务逻辑。
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self.setWindowTitle("医保清算科室影响分析系统")
        self.setWindowIcon(load_window_icon())
        self.setMinimumSize(px("size.sidebar") * 3, px("size.row") * 12)

        central = _styled(QWidget(self))
        layout = QVBoxLayout(central)
        layout.setContentsMargins(px("space.4"), px("space.3"), px("space.4"), px("space.3"))
        layout.setSpacing(px("space.3"))

        title_box = QVBoxLayout()
        title_box.setSpacing(px("space.1", 2))
        title_box.addWidget(_label("医保清算科室影响分析系统", role="title"))
        self.subtitle_label = _label("", role="caption")
        title_box.addWidget(self.subtitle_label)
        layout.addLayout(title_box)
        self.subtitle_label.setText("主屏骨架 · 灰度占位，未接业务数据")

        self.summary_bar = SummaryBar(central)
        layout.addWidget(self.summary_bar)

        splitter = _RatioSplitter(self._SPLIT_RATIO, central)
        splitter.setFrameShape(QFrame.NoFrame)
        splitter.setHandleWidth(px("space.1", 4))

        self.difference_panel = DifferenceListPanel(splitter)
        splitter.addWidget(self.difference_panel)
        self.evidence_panel = EvidencePanel(splitter)
        splitter.addWidget(self.evidence_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        self.splitter = splitter
        layout.addWidget(splitter, 1)

        self.speech_drawer = SpeechDrawer(central)
        layout.addWidget(self.speech_drawer)

        self.action_bar = ActionBar(central)
        layout.addWidget(self.action_bar)

        self.setCentralWidget(central)

    def state_hosts(self) -> tuple[StateHost, ...]:
        """返回全部状态位容器（机检用）。"""
        return (
            self.difference_panel.state_host,
            self.evidence_panel.state_host,
            self.speech_drawer.state_host,
        )

    # 差异清单是主角：默认占六成宽度，依据三栏占四成。
    _SPLIT_RATIO = 0.6

    def set_panel_state(self, target: str, state: str) -> None:
        """统一设置某个区域的状态。

        ``target`` 取 ``difference`` / ``evidence`` / ``speech``；
        ``state`` 取 :data:`STATE_CLASSES` 的键。
        """
        mapping = {
            "difference": self.difference_panel.state_host,
            "evidence": self.evidence_panel.state_host,
            "speech": self.speech_drawer.state_host,
        }
        if target not in mapping:
            raise ValueError(f"未知区域：{target}；可用 {sorted(mapping)}")
        mapping[target].set_state(state)

    def tray_icon(self) -> QIcon:
        """托盘与应用共用的图标（托盘常驻行为由后续任务实现）。"""
        return load_window_icon()
