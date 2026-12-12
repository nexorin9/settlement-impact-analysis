"""图标资源 —— Lucide SVG 接 QIcon。

界面里禁止 emoji 当图标（``uis/UI_BASELINE.md``「图标」条：桌面端用同一套 SVG）。
本模块只做三件事：

1. 定位 ``icons/`` 目录（环境变量 → 项目根 → 包内），目录缺失时优雅降级为空图标，
   绝不抛异常打断界面；
2. 把 Lucide SVG 里的 ``stroke="currentColor"`` 换成令牌里的实际色值
   —— Qt 的 SVG 渲染器不解析 CSS 关键字，不换就会渲染成黑色甚至空白；
3. 按令牌尺寸（``size.icon*``）与设备像素比渲染成 QPixmap，再包成 QIcon。

图标本身由 ``scripts/fetch_icons.py`` 从公开渠道拉取（锁版本、带完整性校验、
断网时沿用仓库内已提交的缓存）。
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from settlement_impact.ui import theme

__all__ = [
    "ICONS_DIRNAME",
    "ICONS_DIR_ENV_VAR",
    "REQUIRED_ICON_NAMES",
    "OPTIONAL_ICON_NAMES",
    "icons_dir",
    "icon_path",
    "available_icons",
    "load_icon",
    "icon_pixmap",
    "load_window_icon",
]

#: 图标目录名（产品仓库根下）。
ICONS_DIRNAME = "icons"

#: 允许用环境变量指向另一份图标目录（例如院内自备品牌图标）。
ICONS_DIR_ENV_VAR = "SETTLEMENT_ICONS_DIR"

#: 主屏骨架必须具备的五类图标：托盘 / 刷新 / 导出 / 展开 / 确认。
REQUIRED_ICON_NAMES: tuple[str, ...] = ("tray", "refresh", "export", "expand", "confirm")

#: 骨架另外用到的图标（空态、错态、抽屉、折叠箭头）。
OPTIONAL_ICON_NAMES: tuple[str, ...] = ("inbox", "warning", "speech", "collapse")

_SIZE_RE = re.compile(r"^(\d+(?:\.\d+)?)px$")


@lru_cache(maxsize=1)
def _tokens() -> Dict[str, Dict[str, object]]:
    return theme.flatten_tokens(theme.load_tokens())


def _token_px(path: str, default: int = 0) -> int:
    """取一个 ``xxpx`` 型令牌并折成整数。"""
    raw = _tokens().get(path)
    if raw is None:
        return default
    match = _SIZE_RE.match(str(raw["value"]).strip())
    if not match:
        return default
    return int(float(match.group(1)))


def icons_dir() -> Optional[Path]:
    """定位图标目录；找不到时返回 ``None``（调用方降级为空图标）。"""
    override = os.environ.get(ICONS_DIR_ENV_VAR)
    candidates = []
    if override:
        candidates.append(Path(override).expanduser())
    candidates.append(theme.project_root() / ICONS_DIRNAME)
    candidates.append(Path(__file__).resolve().parent / ICONS_DIRNAME)
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return None


def icon_path(name: str) -> Optional[Path]:
    """返回某个逻辑图标名对应的 SVG 路径；没有则返回 ``None``。"""
    directory = icons_dir()
    if directory is None:
        return None
    path = directory / f"{name}.svg"
    return path if path.is_file() else None


def available_icons() -> tuple[str, ...]:
    """返回当前可用的图标名（按逻辑名排序）。"""
    directory = icons_dir()
    if directory is None:
        return ()
    return tuple(sorted(p.stem for p in directory.glob("*.svg")))


def _svg_text(name: str, color: str) -> Optional[str]:
    """读 SVG 源码并把 ``currentColor`` 换成实际色值。"""
    path = icon_path(name)
    if path is None:
        return None
    text = path.read_text(encoding="utf-8")
    return text.replace("currentColor", color)


def icon_pixmap(
    name: str,
    size: str = "size.icon",
    color: str = "color.foreground",
) -> Optional[QPixmap]:
    """把图标渲染成 QPixmap；缺资源或尺寸非法时返回 ``None``。"""
    tokens = _tokens()
    color_item = tokens.get(color)
    if color_item is None:
        return None
    color_value = str(color_item["value"])
    if not color_value.startswith("#"):
        return None

    text = _svg_text(name, color_value)
    if text is None:
        return None

    px_size = _token_px(size, 0)
    if px_size <= 0:
        return None

    renderer = QSvgRenderer(QByteArray(text.encode("utf-8")))
    if not renderer.isValid():
        return None

    ratio = 1.0
    try:
        from PySide6.QtGui import QGuiApplication

        app = QGuiApplication.instance()
        if app is not None:
            ratio = float(app.devicePixelRatio())
    except Exception:  # pragma: no cover - 无 GUI 环境时按 1 倍渲染
        ratio = 1.0

    pixmap = QPixmap(int(px_size * ratio), int(px_size * ratio))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, px_size, px_size))
    painter.end()
    return pixmap


def load_icon(
    name: str,
    size: str = "size.icon",
    color: str = "color.foreground",
) -> QIcon:
    """返回图标；资源缺失时返回空图标（界面降级为纯文字，不抛异常）。"""
    pixmap = icon_pixmap(name, size=size, color=color)
    if pixmap is None:
        return QIcon()
    return QIcon(pixmap)


def load_window_icon() -> QIcon:
    """主窗口 / 托盘共用的应用图标。"""
    return load_icon("tray", size="size.icon-lg", color="color.primary")
