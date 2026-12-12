"""设计令牌加载与 QSS 编译。

令牌真源是 ``design-system/tokens.json``（唯一事实来源，见 ``docs/DESIGN.md``）。
本模块只做三件事：

1. 读取令牌文件并把 ``{a.b.c}`` 形式的引用解析成实际值；
2. 把令牌注入 QSS 模板，编译出覆盖十余类 Qt 控件的主样式表；
3. 提供降级开关（``motion_scale``）：置 0 后所有动效时长归零。

模块内不出现裸色值与裸字号：所有视觉常量一律取自令牌文件。
"""

from __future__ import annotations

import json
import os
import re
import string
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

__all__ = [
    "ThemeTokenError",
    "project_root",
    "tokens_path",
    "load_tokens",
    "flatten_tokens",
    "token_value",
    "theme_qss",
    "write_qss",
    "tokens_css",
    "write_tokens_css",
    "css_variable_name",
    "apply_theme",
    "resolve_font_family",
    "numeric_font_feature",
    "apply_numeric_feature",
    "motion_duration",
    "set_motion_scale",
    "motion_scale",
    "MOTION_LANDINGS",
]

#: 令牌文件相对项目根的路径（写死，不靠环境变量猜）。
TOKENS_RELPATH = Path("design-system") / "tokens.json"

#: 编译产物路径（提交进仓库，供评审与体检用）。
QSS_RELPATH = Path("design-system") / "theme.qss"

#: CSS 镜像路径（导出的 HTML 材料复用同一套取值）。
TOKENS_CSS_RELPATH = Path("design-system") / "tokens.css"

#: 允许用环境变量指向另一份令牌文件（例如院内按科室自定主色）。
TOKENS_ENV_VAR = "SETTLEMENT_THEME_TOKENS"

#: 动效三处落点 + 路由过渡，各自对应的时长令牌。
MOTION_LANDINGS: Dict[str, str] = {
    "hover": "duration.1",
    "expand": "duration.3",
    "refresh": "duration.2",
    "route": "duration.4",
}

#: 数值列等宽数字（tabular-nums）。Qt 侧映射到 QFont 的 tnum 特性。
NUMERIC_FEATURE_TOKEN = "font.feature.numeric"

_REQUIRED_TOKENS: Tuple[str, ...] = (
    "color.primary",
    "color.on-primary",
    "color.accent",
    "color.background",
    "color.surface",
    "color.foreground",
    "color.foreground-muted",
    "color.foreground-placeholder",
    "color.border",
    "color.row-hover",
    "color.row-selected",
    "color.ring",
    "color.success",
    "color.warning",
    "color.danger",
    "color.info",
    "color.skeleton",
    "font.family.sans",
    "font.family.sans-qt",
    "font.size.base",
    "font.weight.medium",
    "space.2",
    "radius.md",
    "duration.1",
    "duration.2",
    "duration.3",
    "duration.4",
    "size.control-md",
)

_REFERENCE_RE = re.compile(r"^\{([a-zA-Z0-9_.\-]+)\}$")

#: 全局动效比例。1.0 为正常；0 表示一次性关闭全部动效（降级开关）。
_MOTION_SCALE = 1.0


class ThemeTokenError(RuntimeError):
    """令牌文件缺失、损坏或缺关键令牌时抛出。"""


def project_root() -> Path:
    """返回项目根目录（本文件位于 ``<root>/src/settlement_impact/ui/theme.py``）。"""
    return Path(__file__).resolve().parents[3]


def tokens_path() -> Path:
    """返回令牌文件路径：优先环境变量，其次项目根下的真源文件。"""
    override = os.environ.get(TOKENS_ENV_VAR)
    if override:
        return Path(override).expanduser()
    return project_root() / TOKENS_RELPATH


def load_tokens(path: Optional[Path] = None) -> Dict[str, Any]:
    """读取令牌文件，返回嵌套的原始字典。"""
    target = Path(path) if path else tokens_path()
    if not target.is_file():
        raise ThemeTokenError(
            f"找不到令牌文件 {target}；令牌真源在 design-system/tokens.json，"
            f"可用环境变量 {TOKENS_ENV_VAR} 指向院内自定版本。"
        )
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:  # pragma: no cover - 令牌文件损坏属部署问题
        raise ThemeTokenError(f"令牌文件 {target} 不是合法 JSON：{exc}") from exc
    if not isinstance(raw, dict):
        raise ThemeTokenError(f"令牌文件 {target} 顶层必须是对象")
    return raw


def _walk(node: Any, prefix: str, out: Dict[str, Dict[str, Any]]) -> None:
    if not isinstance(node, dict):
        return
    if "$value" in node:
        out[prefix] = {"value": node["$value"], "type": node.get("$type", "")}
        return
    for key, child in node.items():
        if key.startswith("$"):
            continue
        path = f"{prefix}.{key}" if prefix else key
        _walk(child, path, out)


def flatten_tokens(raw: Mapping[str, Any]) -> Dict[str, Dict[str, Any]]:
    """把嵌套令牌摊平成 ``点分路径 -> {value, type}``，并解析 ``{a.b.c}`` 引用。"""
    flat: Dict[str, Dict[str, Any]] = {}
    _walk(raw, "", flat)

    resolved: Dict[str, Dict[str, Any]] = {}
    pending = dict(flat)
    for _ in range(5):
        if not pending:
            break
        still_pending: Dict[str, Dict[str, Any]] = {}
        for path, item in pending.items():
            value = item["value"]
            match = _REFERENCE_RE.match(value) if isinstance(value, str) else None
            if match and match.group(1) in resolved:
                ref = resolved[match.group(1)]
                resolved[path] = {"value": ref["value"], "type": ref["type"]}
            elif match and match.group(1) in flat and match.group(1) != path:
                still_pending[path] = item
            else:
                resolved[path] = item
        if len(still_pending) == len(pending):
            # 引用成环或指向不存在的令牌：保留原值，交由校验环节报错。
            resolved.update(still_pending)
            break
        pending = still_pending
    return resolved


def token_value(tokens: Mapping[str, Mapping[str, Any]], path: str, default: Any = None) -> Any:
    """按点分路径取令牌值。"""
    item = tokens.get(path)
    if item is None:
        return default
    return item["value"]


def _require(tokens: Mapping[str, Mapping[str, Any]]) -> None:
    missing = [path for path in _REQUIRED_TOKENS if path not in tokens]
    if missing:
        raise ThemeTokenError("令牌文件缺少必备令牌：" + "、".join(missing))


def _qss_value(value: Any, token_type: str) -> str:
    """把令牌值转成可直接写进 QSS 的字面量。"""
    if token_type == "duration":
        return f"{int(value)}ms"
    if token_type == "number":
        return str(value)
    if token_type == "fontWeight":
        return str(int(value))
    if isinstance(value, (int, float)):
        return str(value)
    return str(value)


def _flatten_for_template(tokens: Mapping[str, Mapping[str, Any]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for path, item in tokens.items():
        out[path] = _qss_value(item["value"], item.get("type", ""))
    return out


#: QSS 模板。所有视觉常量一律以 ${令牌路径} 占位，由令牌文件注入。
class _TokenTemplate(string.Template):
    """允许占位符里带点与连字符（令牌路径形如 ``${color.on-primary}``）。"""

    idpattern = r"[a-zA-Z_][a-zA-Z0-9_.\-]*"


QSS_TEMPLATE = _TokenTemplate(
    """/* ============================================================
 * 医保清算科室影响分析系统 —— 主样式表
 * 由 src/settlement_impact/ui/theme.py 从 design-system/tokens.json 编译生成
 * 请勿直接改这个文件：改令牌，再重新编译。
 *
 * 动效降级：QSS 不支持媒体查询，Qt 端等价于 Web 端 prefers-reduced-motion
 * 的降级开关是 ui/theme.py 的 motion_scale，置 0 后所有动效时长归零
 * （见 docs/DESIGN.md「一次性降级开关」）。
 *
 * 动效时长令牌：行悬停 ${motion.hover} / 三栏展开 ${motion.expand}
 *              新批次刷新 ${motion.refresh} / 路由切换 ${motion.route}
 * ============================================================ */

/* ---------------- 基础层 ---------------- */
QWidget {
    color: ${color.foreground};
    font-family: ${font.family.sans-qt};
    font-size: ${font.size.base};
}
/* 底色只落在窗口与有角色的容器上：若给所有 QWidget 都铺一层底色，
   白卡片里的标签会跟着铺成页面底色，视觉上变成一块块灰斑。 */
QMainWindow, QDialog {
    background-color: ${color.background};
}
QLabel {
    background-color: transparent;
}
QWidget[role="card"] {
    background-color: ${color.surface};
    border: 1px solid ${color.border};
    border-radius: ${radius.md};
}
QWidget[role="summary-bar"] {
    background-color: ${color.surface};
    border-bottom: 1px solid ${color.border};
}
QWidget[role="evidence-panel"] {
    background-color: ${color.surface-muted};
    border-left: 1px solid ${color.border};
}
QWidget[role="speech-drawer"] {
    background-color: ${color.surface};
    border-top: 1px solid ${color.border};
}
QWidget[role="skeleton"] {
    background-color: ${color.skeleton};
    border-radius: ${radius.sm};
}
QWidget[role="overlay"] {
    background-color: ${color.overlay};
}

/* ---------------- 按钮 ---------------- */
QPushButton {
    background-color: ${color.surface};
    color: ${color.foreground};
    border: 1px solid ${color.border};
    border-radius: ${radius.md};
    padding: ${space.2} ${space.4};
    min-height: ${size.control-md};
    font-size: ${font.size.base};
    font-weight: ${font.weight.medium};
}
QPushButton:hover {
    background-color: ${color.row-hover};
    border-color: ${color.primary};
}
QPushButton:pressed {
    background-color: ${color.surface-muted};
}
QPushButton:focus {
    border: 2px solid ${color.ring};
}
QPushButton:disabled {
    background-color: ${color.surface-muted};
    color: ${color.foreground-placeholder};
    border-color: ${color.border};
}
QPushButton[variant="primary"] {
    background-color: ${color.primary};
    color: ${color.on-primary};
    border: 1px solid ${color.primary};
    font-weight: ${font.weight.semibold};
}
QPushButton[variant="primary"]:hover {
    background-color: ${color.primary-hover};
    border-color: ${color.primary-hover};
}
QPushButton[variant="primary"]:pressed {
    background-color: ${color.primary-pressed};
}
QPushButton[variant="primary"]:disabled {
    background-color: ${color.surface-muted};
    color: ${color.foreground-placeholder};
    border-color: ${color.border};
}
QPushButton[variant="danger"] {
    background-color: ${color.danger};
    color: ${color.on-primary};
    border: 1px solid ${color.danger};
}
QPushButton[variant="danger"]:hover {
    background-color: ${color.danger-hover};
    border-color: ${color.danger-hover};
}
QPushButton[variant="danger"]:pressed {
    background-color: ${color.danger-pressed};
}
QPushButton[variant="ghost"] {
    background-color: transparent;
    border: 1px solid transparent;
    color: ${color.foreground-muted};
}
QPushButton[variant="ghost"]:hover {
    background-color: ${color.row-hover};
    color: ${color.foreground};
}

/* ---------------- 图标按钮 ---------------- */
QToolButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: ${radius.sm};
    padding: ${space.1};
    min-width: ${size.control-sm};
    min-height: ${size.control-sm};
}
QToolButton:hover {
    background-color: ${color.row-hover};
    border-color: ${color.border};
}
QToolButton:pressed {
    background-color: ${color.surface-muted};
}
QToolButton:focus {
    border: 2px solid ${color.ring};
}
QToolButton:disabled {
    color: ${color.foreground-placeholder};
    background-color: transparent;
}

/* ---------------- 输入控件 ---------------- */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox {
    background-color: ${color.surface};
    color: ${color.foreground};
    border: 1px solid ${color.border};
    border-radius: ${radius.sm};
    padding: ${space.1} ${space.3};
    min-height: ${size.control-md};
    font-size: ${font.size.base};
    selection-background-color: ${color.primary};
    selection-color: ${color.on-primary};
}
QLineEdit:hover, QTextEdit:hover, QSpinBox:hover {
    border-color: ${color.primary};
}
QLineEdit:focus, QTextEdit:focus, QSpinBox:focus {
    border: 2px solid ${color.ring};
}
QLineEdit:disabled, QTextEdit:disabled {
    background-color: ${color.surface-muted};
    color: ${color.foreground-placeholder};
    border-color: ${color.border};
}
QLineEdit[invalid="true"] {
    border: 2px solid ${color.danger};
}
QLineEdit::placeholder {
    color: ${color.foreground-placeholder};
}
QComboBox {
    background-color: ${color.surface};
    color: ${color.foreground};
    border: 1px solid ${color.border};
    border-radius: ${radius.sm};
    padding: ${space.1} ${space.3};
    min-height: ${size.control-md};
}
QComboBox:hover { border-color: ${color.primary}; }
QComboBox:focus { border: 2px solid ${color.ring}; }
QComboBox:disabled {
    background-color: ${color.surface-muted};
    color: ${color.foreground-placeholder};
}
QComboBox::drop-down {
    border: none;
    width: ${size.control-sm};
}
QComboBox QAbstractItemView {
    background-color: ${color.surface};
    border: 1px solid ${color.border};
    selection-background-color: ${color.row-selected};
    selection-color: ${color.foreground};
    /* 不写 outline:none：下拉列表保留默认焦点框，焦点可见由基线统一管 */
}
QCheckBox {
    color: ${color.foreground};
    spacing: ${space.2};
    font-size: ${font.size.base};
    /* 预留 2px 描边位：focus 时换成焦点环，状态切换不引起布局跳动 */
    border: 2px solid transparent;
    border-radius: ${radius.sm};
}
QCheckBox:focus {
    border: 2px solid ${color.ring};
}
QCheckBox::indicator {
    width: ${size.icon};
    height: ${size.icon};
    border: 1px solid ${color.border};
    border-radius: ${radius.sm};
    background-color: ${color.surface};
}
QCheckBox::indicator:checked {
    background-color: ${color.primary};
    border: 1px solid ${color.primary};
}
QCheckBox::indicator:disabled {
    background-color: ${color.surface-muted};
    border-color: ${color.border};
}
QCheckBox::indicator:focus {
    border: 2px solid ${color.ring};
}

/* ---------------- 表格（核查类产品的主角） ---------------- */
QTableView, QTableWidget {
    background-color: ${color.surface};
    alternate-background-color: ${color.surface};
    color: ${color.foreground};
    border: 1px solid ${color.border};
    border-radius: ${radius.md};
    gridline-color: ${color.divider};
    selection-background-color: ${color.row-selected};
    selection-color: ${color.foreground};
    font-size: ${font.size.sm};
}
QTableView:focus, QTableWidget:focus {
    border: 2px solid ${color.ring};
}
QTableView::item, QTableWidget::item {
    padding: ${space.2} ${space.3};
    border: none;
}
QTableView::item:hover, QTableWidget::item:hover {
    background-color: ${color.row-hover};
}
QTableView::item:selected, QTableWidget::item:selected {
    background-color: ${color.row-selected};
    color: ${color.foreground};
}
QTableView::item:disabled {
    color: ${color.foreground-placeholder};
}
QHeaderView {
    background-color: ${color.surface-muted};
    border: none;
}
QHeaderView::section {
    background-color: ${color.surface-muted};
    color: ${color.foreground-muted};
    border: none;
    border-right: 1px solid ${color.divider};
    border-bottom: 1px solid ${color.border};
    padding: ${space.2} ${space.3};
    font-size: ${font.size.xs};
    font-weight: ${font.weight.semibold};
}
QHeaderView::section:hover {
    color: ${color.foreground};
}
QTableCornerButton::section {
    background-color: ${color.surface-muted};
    border: none;
    border-bottom: 1px solid ${color.border};
}

/* ---------------- 页签 ---------------- */
QTabWidget::pane {
    border: 1px solid ${color.border};
    border-radius: ${radius.md};
    background-color: ${color.surface};
    top: -1px;
}
QTabBar {
    background-color: transparent;
    qproperty-drawBase: 0;
}
QTabBar::tab {
    background-color: transparent;
    color: ${color.foreground-muted};
    border: 1px solid transparent;
    border-bottom: 2px solid transparent;
    padding: ${space.2} ${space.4};
    min-height: ${size.control-sm};
    font-size: ${font.size.base};
}
QTabBar::tab:hover {
    color: ${color.foreground};
    background-color: ${color.row-hover};
}
QTabBar::tab:selected {
    color: ${color.primary};
    border-bottom: 2px solid ${color.primary};
    font-weight: ${font.weight.semibold};
}
QTabBar::tab:disabled {
    color: ${color.foreground-placeholder};
}
QTabBar::tab:focus {
    border: 2px solid ${color.ring};
}

/* ---------------- 滚动条 ---------------- */
QScrollBar:vertical {
    background-color: transparent;
    width: ${size.icon-lg};
    margin: 0;
}
QScrollBar::handle:vertical {
    background-color: ${color.border};
    border-radius: ${radius.sm};
    min-height: ${size.control-lg};
}
QScrollBar::handle:vertical:hover {
    background-color: ${color.foreground-placeholder};
}
QScrollBar:horizontal {
    background-color: transparent;
    height: ${size.icon-lg};
    margin: 0;
}
QScrollBar::handle:horizontal {
    background-color: ${color.border};
    border-radius: ${radius.sm};
    min-width: ${size.control-lg};
}
QScrollBar::handle:horizontal:hover {
    background-color: ${color.foreground-placeholder};
}
QScrollBar::add-line, QScrollBar::sub-line {
    height: 0;
    width: 0;
}
QScrollBar::add-page, QScrollBar::sub-page {
    background-color: transparent;
}

/* ---------------- 菜单 / 提示 ---------------- */
QMenu {
    background-color: ${color.surface};
    border: 1px solid ${color.border};
    border-radius: ${radius.md};
    padding: ${space.1};
}
QMenu::item {
    padding: ${space.2} ${space.4};
    border-radius: ${radius.sm};
    color: ${color.foreground};
    min-height: ${size.row-compact};
}
QMenu::item:selected {
    background-color: ${color.row-selected};
    color: ${color.foreground};
}
QMenu::item:disabled {
    color: ${color.foreground-placeholder};
}
QMenu::separator {
    height: 1px;
    background-color: ${color.divider};
    margin: ${space.1} ${space.2};
}
QToolTip {
    background-color: ${color.foreground};
    color: ${color.on-primary};
    border: 1px solid ${color.foreground};
    border-radius: ${radius.sm};
    padding: ${space.1} ${space.2};
    font-size: ${font.size.xs};
}

/* ---------------- 进度与状态 ---------------- */
QProgressBar {
    background-color: ${color.surface-muted};
    border: 1px solid ${color.border};
    border-radius: ${radius.sm};
    text-align: center;
    color: ${color.foreground-muted};
    font-size: ${font.size.xs};
    min-height: ${size.control-sm};
}
QProgressBar::chunk {
    /* 浅底 + 主色描边：文字压在 chunk 上时仍可读（深底 chunk 会吃掉深色文字） */
    background-color: ${color.row-selected};
    border: 1px solid ${color.primary};
    border-radius: ${radius.sm};
}
QStatusBar {
    background-color: ${color.surface};
    color: ${color.foreground-muted};
    border-top: 1px solid ${color.border};
    font-size: ${font.size.xs};
}
QStatusBar::item { border: none; }
QGroupBox {
    border: 1px solid ${color.border};
    border-radius: ${radius.md};
    margin-top: ${space.4};
    padding-top: ${space.3};
    font-size: ${font.size.base};
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: ${space.3};
    padding: 0 ${space.2};
    color: ${color.foreground-muted};
    font-size: ${font.size.xs};
    font-weight: ${font.weight.semibold};
}

/* ---------------- 文字与状态标签 ---------------- */
QLabel {
    color: ${color.foreground};
    font-size: ${font.size.base};
}
QLabel[role="title"] {
    font-size: ${font.size.xl};
    font-weight: ${font.weight.semibold};
}
QLabel[role="section"] {
    font-size: ${font.size.lg};
    font-weight: ${font.weight.semibold};
}
QLabel[role="caption"] {
    color: ${color.foreground-muted};
    font-size: ${font.size.xs};
}
QLabel[role="numeric"] {
    font-size: ${font.size.xl};
    font-weight: ${font.weight.semibold};
}
QLabel[status="diff"] {
    color: ${color.danger};
    background-color: ${color.danger-surface};
    border-radius: ${radius.sm};
    padding: ${space.1} ${space.2};
    font-size: ${font.size.xs};
    font-weight: ${font.weight.medium};
}
QLabel[status="same"] {
    color: ${color.success};
    background-color: ${color.success-surface};
    border-radius: ${radius.sm};
    padding: ${space.1} ${space.2};
    font-size: ${font.size.xs};
    font-weight: ${font.weight.medium};
}
QLabel[status="unverified"] {
    color: ${color.warning};
    background-color: ${color.warning-surface};
    border-radius: ${radius.sm};
    padding: ${space.1} ${space.2};
    font-size: ${font.size.xs};
    font-weight: ${font.weight.medium};
}
QLabel[status="excluded"] {
    color: ${color.foreground-muted};
    background-color: ${color.surface-muted};
    border-radius: ${radius.sm};
    padding: ${space.1} ${space.2};
    font-size: ${font.size.xs};
    font-weight: ${font.weight.medium};
}
QLabel[status="info"] {
    color: ${color.info};
    background-color: ${color.info-surface};
    border-radius: ${radius.sm};
    padding: ${space.1} ${space.2};
    font-size: ${font.size.xs};
    font-weight: ${font.weight.medium};
}
QLabel[state="empty"] {
    color: ${color.foreground-muted};
    font-size: ${font.size.base};
    padding: ${space.6} ${space.4};
}
QLabel[state="error"] {
    color: ${color.danger};
    background-color: ${color.danger-surface};
    border: 1px solid ${color.danger};
    border-radius: ${radius.md};
    padding: ${space.3} ${space.4};
    font-size: ${font.size.sm};
}
QLabel[state="loading"] {
    color: ${color.foreground-muted};
    font-size: ${font.size.sm};
}
QLabel[state="skeleton"] {
    background-color: ${color.skeleton};
    color: ${color.skeleton};
    border-radius: ${radius.sm};
    font-size: ${font.size.sm};
}

/* ---------------- 七态状态镜像 ----------------
 * 悬停 / 按下 / 焦点 / 禁用由上面的伪状态承担（QSS 只有 :focus，没有 :focus-visible）。
 * 加载 / 空 / 错需要一块「状态位」容器来承载，这里给 role="state-host" 的容器
 * 补齐八类状态名：程序侧把当前状态写成 state-class 动态属性，
 * 样式按属性选择器落。真实交互仍走伪状态，这层镜像是给离屏截图与
 * 自动机检核对「七态是否齐全、是否真被设置过」用的。
 * 边框宽度恒为 1px，切换状态不改几何，不引起布局跳动。 */
QWidget[role="state-host"] {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: ${radius.md};
}
QWidget[role="state-host-content"] {
    background-color: transparent;
}
QWidget[role="state-host"][state-class="state-default"] {
    border-color: transparent;
}
QWidget[role="state-host"][state-class="state-hover"] {
    border-color: ${color.primary};
}
QWidget[role="state-host"][state-class="state-pressed"] {
    border-color: ${color.primary-pressed};
}
QWidget[role="state-host"][state-class="state-focus"] {
    border-color: ${color.ring};
}
QWidget[role="state-host"][state-class="state-disabled"] {
    background-color: ${color.surface-muted};
    border-color: ${color.border};
}
QWidget[role="state-host"][state-class="state-loading"] {
    background-color: ${color.surface-muted};
    border-color: ${color.border};
}
QWidget[role="state-host"][state-class="state-empty"] {
    background-color: transparent;
    border-color: transparent;
}
QWidget[role="state-host"][state-class="state-error"] {
    background-color: ${color.danger-surface};
    border-color: ${color.danger};
}
"""
)


def motion_scale() -> float:
    """返回当前动效比例（1.0 正常，0 为已关闭）。"""
    return _MOTION_SCALE


def set_motion_scale(scale: float) -> float:
    """一次性降级开关：把动效比例设为 0 即关闭全部动效。"""
    global _MOTION_SCALE
    _MOTION_SCALE = max(0.0, float(scale))
    return _MOTION_SCALE


def motion_duration(landing: str, scale: Optional[float] = None) -> int:
    """返回某处动效的时长（毫秒）。``landing`` 取 :data:`MOTION_LANDINGS` 的键。"""
    if landing not in MOTION_LANDINGS:
        raise ThemeTokenError(f"未知动效落点：{landing}；可用落点 {sorted(MOTION_LANDINGS)}")
    tokens = flatten_tokens(load_tokens())
    value = token_value(tokens, MOTION_LANDINGS[landing])
    if value is None:
        raise ThemeTokenError(f"令牌缺失：{MOTION_LANDINGS[landing]}")
    effective = motion_scale() if scale is None else max(0.0, float(scale))
    return int(round(float(value) * effective))


def theme_qss(
    tokens: Optional[Mapping[str, Mapping[str, Any]]] = None,
    motion_scale_value: Optional[float] = None,
) -> str:
    """由令牌编译出主样式表。``motion_scale_value`` 用于降级开关。"""
    flat = dict(tokens) if tokens is not None else flatten_tokens(load_tokens())
    _require(flat)

    scale = motion_scale() if motion_scale_value is None else max(0.0, float(motion_scale_value))
    values = _flatten_for_template(flat)
    for landing, path in MOTION_LANDINGS.items():
        raw = values.get(path)
        if raw is None:
            continue
        millis = int(round(float(re.sub(r"[^0-9.]", "", raw)) * scale))
        values[f"motion.{landing}"] = f"{millis}ms"

    try:
        return QSS_TEMPLATE.substitute(values)
    except KeyError as exc:  # pragma: no cover - 令牌缺项时给出可定位的提示
        raise ThemeTokenError(f"令牌缺失，QSS 无法编译：{exc}") from exc


def write_qss(dest: Optional[Path] = None) -> Path:
    """把编译结果写到 ``design-system/theme.qss``，返回写入路径。"""
    target = Path(dest) if dest else project_root() / QSS_RELPATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(theme_qss(), encoding="utf-8")
    return target


def css_variable_name(path: str) -> str:
    """令牌路径 → CSS 变量名：``color.on-primary`` → ``--color-on-primary``。"""
    return "--" + path.replace(".", "-")


#: CSS 端字号基数：1rem = 16px（浏览器默认基准）。
CSS_ROOT_FONT_PX = 16

_PX_RE = re.compile(r"^(\d+(?:\.\d+)?)px$")


def _css_dimension(path: str, value: Any, token_type: str) -> str:
    """CSS 镜像取值：字号按 Web 端规则折成 rem，其余尺寸保持 px。"""
    if path.startswith("font.size.") and isinstance(value, str):
        match = _PX_RE.match(value.strip())
        if match:
            rem = float(match.group(1)) / CSS_ROOT_FONT_PX
            text = f"{rem:.4f}".rstrip("0").rstrip(".")
            return f"{text or '0'}rem"
    return _qss_value(value, token_type)


def tokens_css(tokens: Optional[Mapping[str, Mapping[str, Any]]] = None) -> str:
    """把令牌导出成 CSS 自定义属性，供导出的 HTML 材料复用同一套取值。

    Web 端字号一律 rem（``uis/UI_BASELINE.md`` 第二节：字号用 px 会无视浏览器字号偏好），
    间距与圆角保持 px（栅格对齐需要绝对值）。
    """
    flat = dict(tokens) if tokens is not None else flatten_tokens(load_tokens())
    lines = [
        "/* 设计令牌 CSS 镜像 —— 由 src/settlement_impact/ui/theme.py 从",
        "   design-system/tokens.json 导出。改样式请改令牌文件后重新导出。",
        "   字号用 rem（1rem = 16px），间距与圆角用 px。 */",
        ":root {",
    ]
    for path in sorted(flat):
        item = flat[path]
        value = _css_dimension(path, item["value"], item.get("type", ""))
        lines.append(f"  {css_variable_name(path)}: {value};")
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_tokens_css(dest: Optional[Path] = None) -> Path:
    """把 CSS 镜像写到 ``design-system/tokens.css``，返回写入路径。"""
    target = Path(dest) if dest else project_root() / TOKENS_CSS_RELPATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(tokens_css(), encoding="utf-8")
    return target


def resolve_font_family(candidates: Iterable[str]) -> str:
    """在候选字体里挑第一个系统里真实存在的；都没有时退回系统默认。"""
    fallback_list = list(candidates)
    if not fallback_list:
        return "Sans Serif"
    try:
        from PySide6.QtGui import QFontDatabase, QGuiApplication
    except ImportError:  # pragma: no cover - 无 GUI 环境时退回首个候选
        return fallback_list[0]
    if QGuiApplication.instance() is None:
        # 未起 GUI 事件循环时查不到系统字体表（QFontDatabase 需要 QGuiApplication）。
        return fallback_list[0]
    available = set(QFontDatabase.families())
    for name in fallback_list:
        if name in available:
            return name
    return "Sans Serif"


def numeric_font_feature() -> str:
    """数值列等宽特性名（tabular-nums）。"""
    tokens = flatten_tokens(load_tokens())
    return str(token_value(tokens, NUMERIC_FEATURE_TOKEN, "tabular-nums"))


def apply_numeric_feature(font: Any) -> Any:
    """给字体打开等宽数字（tabular-nums 对应 Qt 的 tnum 特性）。"""
    try:
        from PySide6.QtGui import QFont
    except ImportError:  # pragma: no cover
        return font
    feature = numeric_font_feature()
    tag = "tnum" if feature == "tabular-nums" else feature
    try:
        font.setFeature(QFont.Tag(tag), 1)
    except Exception:  # pragma: no cover - 旧版 Qt 无该能力，退回等宽字体
        font.setStyleHint(QFont.StyleHint.TypeWriter)
    return font


def apply_theme(app: Any, tokens: Optional[Mapping[str, Mapping[str, Any]]] = None) -> str:
    """给 QApplication 装上字体与主样式表，返回编译后的 QSS 文本。"""
    flat = dict(tokens) if tokens is not None else flatten_tokens(load_tokens())
    qss = theme_qss(flat)

    from PySide6.QtGui import QFont

    families = token_value(flat, "font.family.fallbacks") or []
    family = resolve_font_family(families)
    size_text = str(token_value(flat, "font.size.base", "14px"))
    size = int(float(re.sub(r"[^0-9.]", "", size_text)))
    font = QFont(family, size)
    apply_numeric_feature(font)
    app.setFont(font)
    try:
        app.setStyle("Fusion")
    except Exception:  # pragma: no cover - 极端平台没有 Fusion 时忽略
        pass
    app.setStyleSheet(qss)
    return qss
