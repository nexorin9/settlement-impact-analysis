"""设计令牌与主样式表的机检。

覆盖任务 2 的验收点：令牌齐全、QSS 覆盖十类以上控件、七态齐备、
代码与样式表里没有裸色值与裸字号、界面资源里没有 emoji 图标、
降级开关生效、编译产物与令牌不漂移。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from settlement_impact.ui import theme

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# 令牌文件本身允许写字面量；其他文件一律不允许。
TOKEN_FILE_NAMES = {
    "tokens.json",
    "tokens.css",
    "theme.qss",
    "theme.py",
    "MASTER.md",
    "DESIGN.md",
}

HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
FONT_SIZE_RE = re.compile(r"font-size\s*:\s*\d+(px|pt|em|rem)", re.I)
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

REQUIRED_TOKEN_PATHS = (
    "color.primary",
    "color.primary-hover",
    "color.primary-pressed",
    "color.on-primary",
    "color.accent",
    "color.background",
    "color.surface",
    "color.foreground",
    "color.foreground-muted",
    "color.foreground-placeholder",
    "color.border",
    "color.divider",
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
    "font.family.mono",
    "font.family.fallbacks",
    "font.size.2xs",
    "font.size.xs",
    "font.size.sm",
    "font.size.base",
    "font.size.lg",
    "font.size.xl",
    "font.size.2xl",
    "font.size.3xl",
    "font.weight.regular",
    "font.weight.medium",
    "font.weight.semibold",
    "font.line-height.title",
    "font.line-height.body",
    "font.feature.numeric",
    "space.1",
    "space.2",
    "space.3",
    "space.4",
    "space.6",
    "space.8",
    "radius.sm",
    "radius.md",
    "radius.lg",
    "shadow.1",
    "shadow.2",
    "shadow.3",
    "duration.1",
    "duration.2",
    "duration.3",
    "duration.4",
    "easing.enter",
    "easing.exit",
    "size.control-sm",
    "size.control-md",
    "size.control-lg",
    "size.row",
    "size.row-compact",
    "size.row-interactive",
    "size.header",
    "motion.hover",
    "motion.expand",
    "motion.refresh",
    "motion.route",
)

REQUIRED_CONTROL_CLASSES = (
    "QMainWindow",
    "QWidget",
    "QPushButton",
    "QToolButton",
    "QLineEdit",
    "QComboBox",
    "QTableView",
    "QHeaderView",
    "QTabWidget",
    "QScrollBar",
    "QMenu",
    "QToolTip",
    "QProgressBar",
    "QStatusBar",
    "QCheckBox",
    "QLabel",
)


@pytest.fixture(scope="module")
def tokens():
    return theme.flatten_tokens(theme.load_tokens())


@pytest.fixture(scope="module")
def qss_text():
    return theme.theme_qss()


@pytest.fixture(scope="module")
def qt_app():
    """起一个离屏 QApplication：查系统字体表与字体特性都需要 GUI 实例。"""
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _source_files() -> list[Path]:
    files: list[Path] = []
    for folder in ("src", "tests", "scripts"):
        base = PROJECT_ROOT / folder
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.is_file() and path.suffix in {".py", ".qss", ".css"}:
                files.append(path)
    return files


def test_tokens_json_has_all_required_paths(tokens):
    missing = [path for path in REQUIRED_TOKEN_PATHS if path not in tokens]
    assert not missing, f"令牌缺项：{missing}"
    assert len(tokens) >= 70, f"令牌数量偏少：{len(tokens)}"


def test_token_groups_have_expected_shape(tokens):
    groups = {path.split(".")[0] for path in tokens}
    assert {"color", "font", "space", "radius", "shadow", "duration", "easing", "size", "motion"} <= groups

    for path, item in tokens.items():
        if path.startswith("color.") and isinstance(item["value"], str):
            assert HEX_RE.fullmatch(item["value"]) or item["value"].startswith("rgba("), f"{path} 取值不像颜色"
        if path.startswith("duration."):
            assert isinstance(item["value"], (int, float)), f"{path} 时长应为数值"
        if path.startswith("font.weight."):
            assert item["value"] in {400, 500, 600}, f"{path} 字重只允许 400/500/600"


def test_font_ladder_matches_baseline(tokens):
    ladder = {
        "2xs": 11,
        "xs": 12,
        "sm": 13,
        "base": 14,
        "lg": 16,
        "xl": 20,
        "2xl": 26,
        "3xl": 32,
    }
    for name, expected in ladder.items():
        value = str(tokens[f"font.size.{name}"]["value"])
        assert value.startswith(str(expected)), f"字号 {name} 应为 {expected}px，实际 {value}"

    assert str(tokens["space.2"]["value"]) == "8px", "间距主栅格应为 8px"
    assert str(tokens["radius.md"]["value"]) == "6px", "控件圆角应为 6px"
    assert [tokens[f"duration.{i}"]["value"] for i in (1, 2, 3, 4)] == [120, 180, 240, 320]


def test_theme_qss_covers_ten_plus_control_classes(qss_text):
    classes = set(re.findall(r"(?m)^\s*(Q[A-Za-z]+)", qss_text))
    assert len(classes) >= 10, f"QSS 只覆盖 {len(classes)} 类控件：{sorted(classes)}"
    missing = [name for name in REQUIRED_CONTROL_CLASSES if name not in classes]
    assert not missing, f"QSS 缺少控件样式：{missing}"
    assert len(qss_text) >= 4000, "QSS 过短，覆盖不到主要控件"


def test_theme_qss_has_seven_states(qss_text):
    state_markers = (
        ":hover",
        ":pressed",
        ":focus",
        ":disabled",
        'QProgressBar',
        'state="loading"',
        'state="empty"',
        'state="error"',
        'role="skeleton"',
    )
    missing = [marker for marker in state_markers if marker not in qss_text]
    assert not missing, f"七态缺失：{missing}"


def test_theme_qss_has_focus_ring_for_interactive_widgets(qss_text):
    focus_rules = re.findall(r"(?m)^\s*(Q[A-Za-z]+[^{]*):focus\s*\{([^}]*)\}", qss_text)
    assert len(focus_rules) >= 5, f"焦点可见规则只有 {len(focus_rules)} 条"
    for selector, body in focus_rules:
        assert "border:" in body and "2px" in body, f"{selector.strip()} 的焦点态缺少 2px 描边"
    assert "outline: none" not in qss_text, "不允许用 outline:none 了事"


def test_no_bare_hex_or_font_size_outside_token_files():
    offenders = []
    for path in _source_files():
        if path.name in TOKEN_FILE_NAMES:
            continue
        text = path.read_text(encoding="utf-8")
        hex_hits = HEX_RE.findall(text)
        font_hits = FONT_SIZE_RE.findall(text)
        if hex_hits or font_hits:
            offenders.append(
                f"{path.relative_to(PROJECT_ROOT).as_posix()}：裸色值 {len(hex_hits)} 处、裸字号 {len(font_hits)} 处"
            )
    assert not offenders, "裸值散落在非令牌文件里：" + "；".join(offenders)


def test_no_emoji_in_ui_resources():
    offenders = []
    for path in _source_files():
        if path.suffix not in {".py", ".qss", ".css"}:
            continue
        text = path.read_text(encoding="utf-8")
        hits = EMOJI_RE.findall(text)
        if hits:
            offenders.append(f"{path.relative_to(PROJECT_ROOT).as_posix()}：{hits[:3]}")
    assert not offenders, "界面资源里出现 emoji：" + "；".join(offenders)


def test_numeric_feature_is_tabular_nums(tokens):
    assert tokens["font.feature.numeric"]["value"] == "tabular-nums"


def test_motion_switch_zeroes_all_durations():
    original = theme.motion_scale()
    try:
        theme.set_motion_scale(0)
        assert theme.motion_scale() == 0.0
        for landing in theme.MOTION_LANDINGS:
            assert theme.motion_duration(landing) == 0
        degraded = theme.theme_qss()
        assert "行悬停 0ms" in degraded, "降级后编译产物里的动效时长应归零"
    finally:
        theme.set_motion_scale(original)
    assert theme.motion_duration("hover") == 120
    assert theme.motion_duration("expand") == 240
    assert theme.motion_duration("refresh") == 180


def test_motion_landings_are_declared_once():
    assert set(theme.MOTION_LANDINGS) == {"hover", "expand", "refresh", "route"}


def test_compiled_artifact_matches_tokens():
    artifact = PROJECT_ROOT / "design-system" / "theme.qss"
    assert artifact.is_file(), "缺少编译产物 design-system/theme.qss"
    assert artifact.read_text(encoding="utf-8") == theme.theme_qss(), "theme.qss 与令牌已漂移，请重新编译"

    css_artifact = PROJECT_ROOT / "design-system" / "tokens.css"
    assert css_artifact.is_file(), "缺少编译产物 design-system/tokens.css"
    assert css_artifact.read_text(encoding="utf-8") == theme.tokens_css()


def test_token_references_are_resolved():
    tokens = theme.flatten_tokens(theme.load_tokens())
    for landing in ("hover", "expand", "refresh", "route"):
        value = tokens[f"motion.{landing}"]["value"]
        assert isinstance(value, (int, float)), f"motion.{landing} 的引用未解析"
        assert value > 0


def test_missing_token_file_raises_clear_error(tmp_path, monkeypatch):
    monkeypatch.setenv(theme.TOKENS_ENV_VAR, str(tmp_path / "nope.json"))
    with pytest.raises(theme.ThemeTokenError) as excinfo:
        theme.load_tokens()
    assert theme.TOKENS_ENV_VAR in str(excinfo.value)


def test_font_family_resolves_to_installed_family(qt_app):
    tokens = theme.flatten_tokens(theme.load_tokens())
    candidates = tokens["font.family.fallbacks"]["value"]
    assert isinstance(candidates, list) and candidates
    resolved = theme.resolve_font_family(candidates)
    assert resolved in candidates


def _tag_key(tag) -> str:
    """QFont.Tag 在不同 PySide6 版本里形态不同：统一折成一个可比较的键。"""
    value = getattr(tag, "value", None)
    if callable(value):
        try:
            return str(value())
        except Exception:  # pragma: no cover - 旧版无 value()
            pass
    return str(tag)


def test_apply_numeric_feature_sets_tnum(qt_app):
    from PySide6.QtGui import QFont

    font = QFont("PingFang SC", 13)
    theme.apply_numeric_feature(font)
    tag_cls = QFont.Tag
    expected = _tag_key(tag_cls.fromString("tnum") if hasattr(tag_cls, "fromString") else tag_cls("tnum"))
    enabled = {_tag_key(tag) for tag in font.featureTags()}
    assert expected in enabled, f"未开启等宽数字：{enabled}"


def test_css_mirror_uses_rem_for_font_sizes():
    """Web 端字号必须用 rem（基线第二节）；QSS 侧仍走 px 令牌。"""
    css = theme.tokens_css()
    assert "--font-size-base: 0.875rem" in css, css[:400]
    assert "--font-size-xs: 0.75rem" in css
    assert f"font-size: {14}px" not in css, "CSS 镜像里不应残留 px 字号"
