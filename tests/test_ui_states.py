"""T33 七态 + 焦点可见 + 动效三处 + 降级开关。"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from settlement_impact.ui import theme
from settlement_impact.ui.skeleton import STATE_CLASSES, SEVEN_STATE_SLOTS

def test_seven_state_slots_complete():
    assert set(STATE_CLASSES) >= {"default","hover","pressed","focus","disabled","loading","empty","error"}
    assert len(SEVEN_STATE_SLOTS) >= 7

def test_motion_durations_from_tokens():
    for landing in ("hover","expand","refresh","route"):
        ms = theme.motion_duration(landing)
        assert ms in (120,180,240,320), (landing, ms)

def test_motion_downgrade_switch():
    theme.set_motion_scale(0.0)
    assert all(theme.motion_duration(x) == 0 for x in ("hover","expand","refresh","route"))
    theme.set_motion_scale(1.0)

def test_focus_ring_in_qss():
    qss = theme.theme_qss()
    assert qss.count(":focus") >= 8
    assert "outline" in qss or "border" in qss

def test_qss_covers_ten_widgets():
    qss = theme.theme_qss()
    for w in ("QPushButton","QLineEdit","QComboBox","QTableView","QHeaderView","QScrollBar","QCheckBox","QProgressBar","QLabel","QTabBar"):
        assert w in qss, w
