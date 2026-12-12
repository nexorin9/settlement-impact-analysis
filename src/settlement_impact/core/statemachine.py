"""业务状态机：未核对 → 待核实 → 已确认 / 已排除 → 已回写。

状态由人推进；模型输出不得直接推进业务状态（只能把条目推进到「待核实」）。
非法跃迁硬拒并记 ILLEGAL_TRANSITION。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

UNVERIFIED = "未核对"
PENDING = "待核实"
CONFIRMED = "已确认"
EXCLUDED = "已排除"
WRITTEN_BACK = "已回写"

# 合法迁移表
ALLOWED: dict[str, set[str]] = {
    UNVERIFIED: {PENDING, EXCLUDED},
    PENDING: {CONFIRMED, EXCLUDED},
    CONFIRMED: {WRITTEN_BACK, PENDING},  # 回填后可退回待核实
    EXCLUDED: {PENDING},                 # 人工复核后可重开
    WRITTEN_BACK: set(),                 # 终态
}

# 人工门：模型输出只能推进到这些状态（不得直接确认/回写）
MODEL_ALLOWED_TARGETS = {PENDING}


@dataclass(frozen=True)
class Transition:
    from_state: str
    to_state: str
    operator: str
    basis: str
    at: str
    actor_kind: str = "human"  # human | model


class StateMachineError(ValueError):
    """非法跃迁 / 越权迁移。code 固定为 ILLEGAL_TRANSITION。"""

    def __init__(self, message: str, code: str = "ILLEGAL_TRANSITION"):
        self.code = code
        super().__init__(message)


class BusinessStateMachine:
    """每条差异一个实例：维护当前状态与变更历史。"""

    def __init__(self, initial: str = UNVERIFIED):
        if initial not in ALLOWED:
            raise StateMachineError(f"未知初始状态：{initial}")
        self.state = initial
        self.history: list[Transition] = []

    def can_transition(self, target: str) -> bool:
        return target in ALLOWED.get(self.state, set())

    def transition(
        self,
        target: str,
        operator: str,
        basis: str,
        actor_kind: str = "human",
    ) -> Transition:
        """执行迁移；非法或模型越权时硬拒，且不落历史。"""
        if target not in ALLOWED.get(self.state, set()):
            raise StateMachineError(f"非法跃迁 {self.state} → {target}")
        if actor_kind == "model" and target not in MODEL_ALLOWED_TARGETS:
            raise StateMachineError(
                f"模型输出不得推进到 {target}（仅允许 {PENDING}，需人工确认）"
            )
        if not operator.strip():
            raise StateMachineError("状态变更必须携带操作者")
        trx = Transition(
            from_state=self.state,
            to_state=target,
            operator=operator,
            basis=basis,
            at=datetime.now(timezone.utc).isoformat(),
            actor_kind=actor_kind,
        )
        self.state = target
        self.history.append(trx)
        return trx

    def snapshot(self) -> dict:
        return {
            "state": self.state,
            "history": [t.__dict__ for t in self.history],
        }


def legal_paths() -> dict[str, list[str]]:
    """供文档与测试核对的合法迁移视图。"""
    return {k: sorted(v) for k, v in ALLOWED.items()}
