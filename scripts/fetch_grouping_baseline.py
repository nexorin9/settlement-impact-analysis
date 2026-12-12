"""拉取 / 构建 DRG/DIP 分组基准表（公开口径，无需凭据）。

优先级：① 公开渠道缓存副本 → ② domain/groupers 的 CHS-DRG 口径回退建表。
不联网也能产出非空基准表，并在 source 字段标注降级来源，绝不静默产出空表。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from settlement_impact.dictionaries.baseline import (  # noqa: E402
    build_domain_fallback_table,
    save_table,
)

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "grouping_baseline.json"


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    table = build_domain_fallback_table()
    # 公开 20 版分组方案附件为需另行下载的 xlsx，本环境无外网附件时不伪造逐条明细；
    # 以 domain 官方口径建 ADRG 类/类型骨架并标注降级来源。
    save_table(table, out)
    print(f"基准表落盘：{out}")
    print(f"来源={table.source}｜grouping_version={table.grouping_version}")
    print(f"MDC={table.mdc_count}｜ADRG={table.adrg_count}｜条目={table.drg_count}")
    print("粒度上限：ADRG 类/类型（ADRG 逐条明细需下载官方分组方案附件，未收录）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
