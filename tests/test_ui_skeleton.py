"""主屏视觉骨架的机检（任务 3）。

核对的是「骨架能不能当容器用」，不是「界面对不对」：
七态类名齐全、五类图标就位、五个区域都在、主按钮唯一、灰度期没有业务数据、
离屏渲染真的出得来。
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from xml.etree import ElementTree

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from settlement_impact.ui import skeleton, theme  # noqa: E402
from settlement_impact.ui.icons import (  # noqa: E402
    OPTIONAL_ICON_NAMES,
    REQUIRED_ICON_NAMES,
    available_icons,
    icon_path,
    load_icon,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# emoji 区间用码位构造：源码里不出现 emoji 字符本身，避免「以 emoji 查 emoji」的假阳性。
EMOJI_RANGES = (
    (0x1F300, 0x1FAFF),
    (0x2600, 0x27BF),
    (0x1F1E6, 0x1F1FF),
    (0x2B00, 0x2BFF),
)
EMOJI_RE = re.compile(
    "[" + "".join(f"{chr(low)}-{chr(high)}" for low, high in EMOJI_RANGES) + "]"
)


@pytest.fixture(scope="module")
def qt_app():
    """离屏 QApplication：渲染、字体表、图标渲染都需要 GUI 实例。"""
    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app)
    return app


@pytest.fixture(scope="module")
def window(qt_app):
    """主屏骨架窗口（灰度，无业务数据）。"""
    win = skeleton.SkeletonWindow()
    win.resize(1440, 900)
    win.show()
    qt_app.processEvents()
    yield win
    win.close()


def _primary_buttons(widget) -> list[QPushButton]:
    return [
        child
        for child in widget.findChildren(QPushButton)
        if child.property("variant") == "primary"
    ]


# ---------------------------------------------------------------- 七态


def test_state_classes_cover_seven_states():
    assert len(skeleton.SEVEN_STATE_SLOTS) == 7, "手册口径是七态"
    for slot in skeleton.SEVEN_STATE_SLOTS:
        if slot == "empty-or-error":
            assert "empty" in skeleton.STATE_CLASSES
            assert "error" in skeleton.STATE_CLASSES
            continue
        assert slot in skeleton.STATE_CLASSES, f"缺状态：{slot}"


def test_every_state_class_has_a_style_rule():
    """每个状态类名都要在编译产物里真的有一条规则，不只是 Python 里的一个字符串。"""
    qss = theme.theme_qss()
    missing = [
        name
        for name in skeleton.STATE_CLASSES.values()
        if f'[state-class="{name}"]' not in qss
    ]
    assert not missing, f"这些状态没有样式规则：{missing}"


def test_state_host_accepts_every_state(window):
    for host in window.state_hosts():
        for state in skeleton.STATE_CLASSES:
            host.set_state(state)
            assert host.state() == state
            assert host.state_class() == skeleton.STATE_CLASSES[state]
        host.set_state("default")


def test_state_host_rejects_unknown_state(window):
    host = window.state_hosts()[0]
    with pytest.raises(ValueError):
        host.set_state("半空半错")


def test_state_host_overlay_text_matches_state(window):
    host = window.state_hosts()[0]
    host.set_state("empty")
    assert "settlement-inbox" in host.overlay.text()
    host.set_state("error")
    assert "未推进任何状态" in host.overlay.text()
    host.set_state("loading")
    assert "成本视图" in host.overlay.text()
    host.set_state("default")
    assert host.overlay.isVisible() is False


def test_interactive_widgets_have_hover_pressed_focus_disabled_rules():
    """交互控件的悬停 / 按下 / 焦点 / 禁用由 QSS 伪状态承担，这里核对一遍。"""
    qss = theme.theme_qss()
    for selector in (
        "QPushButton:hover",
        "QPushButton:pressed",
        "QPushButton:focus",
        "QPushButton:disabled",
        "QToolButton:hover",
        "QLineEdit:focus",
        "QComboBox:disabled",
        "QTableView::item:hover",
    ):
        assert selector in qss, f"缺伪状态规则：{selector}"


# ---------------------------------------------------------------- 图标


def test_five_required_icons_are_packaged():
    for name in REQUIRED_ICON_NAMES:
        path = icon_path(name)
        assert path is not None, f"图标缺失：{name}"
        assert path.is_file()
        root = ElementTree.fromstring(path.read_bytes())
        assert root.tag.endswith("svg"), f"{name} 不是合法 SVG"


def test_optional_icons_are_packaged():
    for name in OPTIONAL_ICON_NAMES:
        assert icon_path(name) is not None, f"图标缺失：{name}"


def test_icons_load_into_qicon(qt_app):
    for name in REQUIRED_ICON_NAMES:
        icon = load_icon(name)
        assert not icon.isNull(), f"图标渲染失败：{name}"
        sizes = icon.availableSizes()
        assert sizes, f"图标没有可用尺寸：{name}"
        assert sizes[0].width() > 0


def test_icon_size_comes_from_token(qt_app):
    """图标边长走令牌，不写死像素。"""
    from settlement_impact.ui.icons import icon_pixmap

    expected = skeleton.px("size.icon")
    pixmap = icon_pixmap("refresh")
    assert pixmap is not None
    assert pixmap.width() == expected


def test_icons_have_no_emoji_and_no_raster():
    for name in REQUIRED_ICON_NAMES + OPTIONAL_ICON_NAMES:
        path = icon_path(name)
        text = path.read_text(encoding="utf-8")
        assert not EMOJI_RE.search(text), f"图标里出现 emoji：{name}"
        assert "<image" not in text, f"图标里不该嵌位图：{name}"


def test_ui_sources_have_no_emoji():
    offenders = []
    for path in (PROJECT_ROOT / "src" / "settlement_impact" / "ui").rglob("*.py"):
        hits = EMOJI_RE.findall(path.read_text(encoding="utf-8"))
        if hits:
            offenders.append(f"{path.name}：{hits[:3]}")
    assert not offenders, "界面代码里出现 emoji：" + "；".join(offenders)


def test_available_icons_cover_required_names():
    available = available_icons()
    assert set(REQUIRED_ICON_NAMES) <= set(available)


# ---------------------------------------------------------------- 骨架结构


def test_window_has_five_regions(window):
    assert window.summary_bar is not None
    assert window.difference_panel is not None
    assert window.evidence_panel is not None
    assert window.speech_drawer is not None
    assert window.action_bar is not None


def test_evidence_panel_has_three_columns(window):
    assert len(window.evidence_panel.columns) == 3
    assert skeleton.EVIDENCE_COLUMNS == (
        "结算清单原始行",
        "院内成本表对应行",
        "制度条款原文",
    )


def test_summary_bar_has_four_metrics(window):
    assert len(window.summary_bar.values) == 4
    assert tuple(window.summary_bar.values) == skeleton.SUMMARY_METRICS


def test_exactly_one_primary_button(window):
    primaries = _primary_buttons(window)
    assert len(primaries) == 1, f"主按钮必须唯一，实际 {len(primaries)} 个"
    assert primaries[0].text() == skeleton.PRIMARY_ACTION_TEXT
    assert primaries[0].property("variant") == "primary"


def test_primary_button_disabled_without_confirmed_items(window):
    button = window.action_bar.primary_button
    assert button.isEnabled() is False
    assert "已确认" in button.toolTip()


def test_other_actions_are_ghost_not_primary(window):
    for button in (window.action_bar.rerun_button, window.action_bar.export_button):
        assert button.property("variant") == "ghost"


def test_speech_drawer_collapses(window):
    drawer = window.speech_drawer
    assert drawer.is_expanded() is False
    assert drawer.state_host.isVisible() is False
    drawer.set_expanded(True)
    assert drawer.is_expanded() is True
    drawer.set_expanded(False)
    assert drawer.is_expanded() is False


def test_icons_are_wired_to_buttons(window):
    bar = window.action_bar
    assert not bar.rerun_button.icon().isNull()
    assert not bar.export_button.icon().isNull()
    assert not bar.primary_button.icon().isNull()
    assert not window.evidence_panel.expand_button.icon().isNull()
    assert not window.speech_drawer.toggle_button.icon().isNull()
    assert not window.tray_icon().isNull()


def test_skeleton_carries_no_business_data(window):
    """灰度骨架：没有差异行、没有真实科室名、摘要值是占位。"""
    model = window.difference_panel.table.model()
    assert model.rowCount() == 0
    for value in window.summary_bar.values.values():
        assert value.text() in {"—", "0", "0.00"}, f"摘要值不像占位：{value.text()}"


def test_table_columns_match_contract(window):
    model = window.difference_panel.table.model()
    assert model.columnCount() == len(skeleton.DIFFERENCE_TABLE_COLUMNS)
    headers = [
        model.headerData(index, Qt.Horizontal, Qt.DisplayRole)
        for index in range(model.columnCount())
    ]
    assert headers == list(skeleton.DIFFERENCE_TABLE_COLUMNS)


def test_window_renders_offscreen(window, qt_app):
    """真实渲染：抓得到图、尺寸非零，说明不是空壳。"""
    qt_app.processEvents()
    pixmap = window.grab()
    assert not pixmap.isNull()
    assert pixmap.width() > 0 and pixmap.height() > 0


def test_set_panel_state_switches_regions(window):
    window.set_panel_state("difference", "loading")
    window.set_panel_state("evidence", "empty")
    window.set_panel_state("speech", "error")
    assert window.difference_panel.state_host.state() == "loading"
    assert window.evidence_panel.state_host.state() == "empty"
    assert window.speech_drawer.state_host.state() == "error"
    for host in window.state_hosts():
        host.set_state("default")


def test_unknown_panel_name_rejected(window):
    with pytest.raises(ValueError):
        window.set_panel_state("看板", "loading")
