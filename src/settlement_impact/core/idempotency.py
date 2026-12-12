"""幂等键与批次指纹去重。

幂等键 = sha256(期间|科室|差异类型|依据锚点)。同键视为同一条差异，重复投递不重复产出。
批次指纹命中已处理记录时直接复用既有差异集合，不重新产出。
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Sequence

from ..canonical import EvidenceAnchor
from ..adapters.fingerprint import FileFingerprint

SequenceAnchor = Sequence


def idempotency_key(
    period: str,
    dept: str,
    diff_type: str,
    anchors: tuple[EvidenceAnchor, ...] | list[EvidenceAnchor] | SequenceAnchor = (),
) -> str:
    """计算差异幂等键。锚点按顺序参与哈希，锚点不同键不同。"""
    anchor_repr = "|".join(f"{a.kind}:{a.source_ref}:{a.locator}" for a in anchors)
    raw = f"{period}|{dept}|{diff_type}|{anchor_repr}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass
class IdempotencyLedger:
    """幂等键台账：同键只登记一次。"""

    keys: dict[str, str] = field(default_factory=dict)  # key -> 差异标识

    def register(self, key: str, finding_id: str) -> bool:
        """返回 True 表示新登记，False 表示重复（应跳过）。"""
        if key in self.keys:
            return False
        self.keys[key] = finding_id
        return True

    def is_duplicate(self, key: str) -> bool:
        return key in self.keys

    def __len__(self) -> int:
        return len(self.keys)


@dataclass
class BatchLedger:
    """批次指纹台账：命中即短路，复用既有差异集合。"""

    processed: dict[str, tuple[str, ...]] = field(default_factory=dict)  # fp.key -> 差异键集合

    def fingerprint_key(self, fp: FileFingerprint) -> str:
        return fp.key()

    def register(self, fp: FileFingerprint, finding_keys: tuple[str, ...]) -> bool:
        key = self.fingerprint_key(fp)
        if key in self.processed:
            return False
        self.processed[key] = finding_keys
        return True

    def reuse(self, fp: FileFingerprint) -> tuple[str, ...] | None:
        """命中已处理批次返回既有差异键集合；未命中返回 None。"""
        return self.processed.get(self.fingerprint_key(fp))
