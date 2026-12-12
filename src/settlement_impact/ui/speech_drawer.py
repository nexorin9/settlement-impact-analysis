"""可折叠发言抽屉：显示三口径分析员发言与主持人裁决，分歧点标「待核实」。"""
from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout

from .skeleton import SpeechDrawer


def fill_speech(drawer: SpeechDrawer, speeches: list[dict], verdict: dict | None = None) -> str:
    """把发言与裁决写进抽屉内容区，返回合并文本便于测试断言。"""
    drawer.state_host.set_state("default")  # 显示内容区，隐藏覆盖层
    content = drawer.state_host.content
    layout: QVBoxLayout = content.layout()
    for i in reversed(range(layout.count())):
        child = layout.itemAt(i).widget()
        if child is not None:
            child.deleteLater()

    lines: list[str] = []
    for s in speeches:
        line = f"[{s.get('analyst', '?')}] {s.get('text', '')}"
        lines.append(line)
        label = QLabel(line)
        label.setWordWrap(True)
        layout.addWidget(label)

    if verdict is not None:
        converged = verdict.get("converged", False)
        prefix = "裁决·收敛" if converged else "裁决·待核实"
        text = f"{prefix}：{verdict.get('conclusion', '')}"
        lines.append(text)
        label = QLabel(text)
        label.setWordWrap(True)
        label.setProperty("state", "default" if converged else "error")
        layout.addWidget(label)

    joined = "\n".join(lines)
    drawer.last_speech.setText(lines[-1] if lines else "（暂无发言）")
    drawer.set_expanded(True)
    return joined
