"""模型不可达四段降级：每段产出可核对产物且不推进业务状态。

① 探查降级 → 字典驱动确定性查询（差异清单无归因）
② 论坛降级 → 纯监控模式（不假装收敛）
③ JSON 修复失败 → 标「待核实（模型输出不可解析）」
④ 只读视图不可用 → 标「待核实（缺数据）」，不猜成本
"""
from __future__ import annotations

from dataclasses import dataclass

TIER_PROBE = "探查降级-字典驱动"
TIER_FORUM = "论坛降级-纯监控"
TIER_JSON = "解析失败-待核实"
TIER_DATA = "缺数据-待核实"


@dataclass(frozen=True)
class DegradeArtifact:
    """每段降级的产物：档位 + 可核对说明 + 状态（一律停在待核实）。"""

    tier: str
    artifact: str
    state: str = "待核实"
    state_advanced: bool = False

    def describe(self) -> str:
        return f"[{self.tier}] {self.artifact}（状态={self.state}，未推进）"


def degrade_probe() -> DegradeArtifact:
    return DegradeArtifact(TIER_PROBE, "差异清单（无归因），由字典驱动确定性查询产出")


def degrade_forum(divergences: int) -> DegradeArtifact:
    return DegradeArtifact(TIER_FORUM, f"纯监控模式，{divergences} 个分歧点显式列待核实，不产生虚假收敛")


def degrade_json() -> DegradeArtifact:
    return DegradeArtifact(TIER_JSON, "该条标待核实（模型输出不可解析），不推进状态")


def degrade_missing_data(dept: str = "") -> DegradeArtifact:
    suffix = f"：{dept}" if dept else ""
    return DegradeArtifact(TIER_DATA, f"缺院内成本侧依据{suffix}，不猜成本，相关差异标待核实（缺数据）")


ALL_TIERS = (TIER_PROBE, TIER_FORUM, TIER_JSON, TIER_DATA)
