"""审计链写入：who / when / from_state / to_state / basis_refs / model_meta。

审计与状态由 store.dao 的事务保证同落；导出清单自带留痕，可逐条回溯行号与条款号。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Mapping, Sequence

from ..canonical import EvidenceAnchor


@dataclass(frozen=True)
class AuditRecord:
    who: str
    when_at: str
    from_state: str
    to_state: str
    basis_refs: tuple[str, ...]
    model_meta: Mapping[str, object]
    note: str = ""

    @classmethod
    def create(
        cls,
        who: str,
        from_state: str,
        to_state: str,
        anchors: Sequence[EvidenceAnchor] = (),
        model_meta: Mapping[str, object] | None = None,
        note: str = "",
    ) -> "AuditRecord":
        refs = tuple(f"{a.kind}:{a.source_ref}:{a.locator}" for a in anchors)
        return cls(
            who=who,
            when_at=datetime.now(timezone.utc).isoformat(),
            from_state=from_state,
            to_state=to_state,
            basis_refs=refs,
            model_meta=dict(model_meta or {}),
            note=note,
        )

    def describe(self) -> str:
        return (
            f"[{self.when_at}] {self.who}: {self.from_state} → {self.to_state}"
            f"｜依据 {len(self.basis_refs)} 处｜模型 {self.model_meta.get('model','无')}"
        )


def basis_refs_of(anchors: Sequence[EvidenceAnchor]) -> tuple[str, ...]:
    return tuple(f"{a.kind}:{a.source_ref}:{a.locator}" for a in anchors)
