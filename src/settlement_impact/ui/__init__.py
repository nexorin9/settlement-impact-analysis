"""界面层：设计令牌加载与主样式表编译。

本轮（令牌任务）落地的是令牌层：``theme.py`` 读 ``design-system/tokens.json``
编译出 ``theme.qss``，供后续主窗口骨架与桌面壳直接使用。
"""

from .theme import (
    MOTION_LANDINGS,
    ThemeTokenError,
    apply_numeric_feature,
    apply_theme,
    css_variable_name,
    flatten_tokens,
    load_tokens,
    motion_duration,
    motion_scale,
    numeric_font_feature,
    project_root,
    resolve_font_family,
    set_motion_scale,
    theme_qss,
    token_value,
    tokens_css,
    tokens_path,
    write_qss,
    write_tokens_css,
)

__all__ = [
    "MOTION_LANDINGS",
    "ThemeTokenError",
    "apply_numeric_feature",
    "apply_theme",
    "css_variable_name",
    "flatten_tokens",
    "load_tokens",
    "motion_duration",
    "motion_scale",
    "numeric_font_feature",
    "project_root",
    "resolve_font_family",
    "set_motion_scale",
    "theme_qss",
    "token_value",
    "tokens_css",
    "tokens_path",
    "write_qss",
    "write_tokens_css",
]
