#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""拉取 Lucide 图标到 ``icons/``（脚本化、可重跑、带完整性校验与断网降级）。

图标是界面的一等资源：桌面端用同一套 SVG（``uis/UI_BASELINE.md``「图标」条），
不用 emoji、不用 PNG 位图缩放。

- **正常路径**：按 ``LUCIDE_VERSION`` 锁定的版本从公开 CDN 取 SVG，校验是合法 SVG 后落盘。
- **断网降级**：CDN 不可达时保留仓库里已提交的 ``icons/`` 缓存，不清空、不报错退出。
- **校验**：每个文件必须是含 ``<svg`` 的 XML；命名与 :data:`ICON_SOURCES` 的键一一对应。

运行：
    python3 scripts/fetch_icons.py
    python3 scripts/fetch_icons.py --check   # 只校验本地缓存，不联网
"""
from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.request
from pathlib import Path
from xml.etree import ElementTree

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ICONS_DIR = PROJECT_ROOT / "icons"

#: 锁定的 Lucide 版本，保证图标形态不随上游更新漂移。
LUCIDE_VERSION = "0.454.0"

#: 公开静态资源地址（无需凭据）。
LUCIDE_BASE = f"https://unpkg.com/lucide-static@{LUCIDE_VERSION}/icons"

#: 逻辑图标名 → Lucide 文件名。逻辑名是产品侧用词，不带 Lucide 之外的含义。
ICON_SOURCES: dict[str, str] = {
    "tray": "briefcase-medical",
    "refresh": "rotate-cw",
    "export": "file-down",
    "expand": "chevrons-right",
    "confirm": "check",
    "collapse": "chevron-down",
    "inbox": "folder-open",
    "warning": "triangle-alert",
    "speech": "message-square",
}

#: 单个图标下载超时（秒）。
TIMEOUT_SECONDS = 20


def _fetch(stem: str) -> bytes:
    url = f"{LUCIDE_BASE}/{stem}.svg"
    request = urllib.request.Request(url, headers={"User-Agent": "settlement-impact-analysis/0.1"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read()


def _is_valid_svg(payload: bytes) -> bool:
    """校验下载内容是合法 SVG（能解析且根标签是 svg）。"""
    try:
        root = ElementTree.fromstring(payload)
    except ElementTree.ParseError:
        return False
    return root.tag.endswith("svg")


def fetch_all(check_only: bool = False) -> int:
    """按 :data:`ICON_SOURCES` 拉取（或校验）全部图标，返回失败个数。"""
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []

    for name, stem in ICON_SOURCES.items():
        target = ICONS_DIR / f"{name}.svg"

        if check_only:
            if not target.is_file() or not _is_valid_svg(target.read_bytes()):
                failures.append(f"{name}：本地缓存缺失或不是合法 SVG")
            continue

        try:
            payload = _fetch(stem)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            # 断网降级：保留已提交的缓存，不清空目录。
            if target.is_file():
                print(f"[降级] {name}：下载失败（{exc}），沿用本地缓存 {target.name}")
                continue
            failures.append(f"{name}：下载失败（{exc}）且本地无缓存")
            continue

        if not _is_valid_svg(payload):
            failures.append(f"{name}：下载内容不是合法 SVG")
            continue

        target.write_bytes(payload)
        print(f"[ok] {name} ← {stem}.svg（{len(payload)} 字节）")

    if failures:
        print("以下图标未就绪：")
        for line in failures:
            print(f"  - {line}")
        return 1

    print(f"图标就绪：{len(ICON_SOURCES)} 个，位于 {ICONS_DIR.relative_to(PROJECT_ROOT)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="拉取 Lucide 图标到 icons/")
    parser.add_argument("--check", action="store_true", help="只校验本地缓存，不联网")
    args = parser.parse_args()
    return fetch_all(check_only=args.check)


if __name__ == "__main__":
    sys.exit(main())
