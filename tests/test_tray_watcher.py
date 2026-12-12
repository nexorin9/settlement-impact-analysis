"""T15 托盘与目录监听：托盘可创建 / 识别新批次 / 重复投递只处理一次。"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from PySide6.QtWidgets import QApplication

@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    return a

def test_tray_created_with_menu(app):
    from settlement_impact.ui.tray import TrayController
    fired = {"open":0,"rerun":0,"quit":0}
    t = TrayController(lambda: fired.__setitem__("open",1),
                       lambda: fired.__setitem__("rerun",1),
                       lambda: fired.__setitem__("quit",1))
    assert t.tray.contextMenu() is not None
    assert t.tray.contextMenu().actions()[0].text() == "打开主窗口"
    t.open_action.trigger(); t.rerun_action.trigger(); t.quit_action.trigger()
    assert all(fired.values())

def test_pending_badge(app):
    from settlement_impact.ui.tray import TrayController
    t = TrayController(lambda:None, lambda:None, lambda:None)
    tip = t.set_pending_count(3)
    assert "待核实 3" in tip and t.pending_count() == 3

def test_watcher_detects_new_batch_once(app, tmp_path):
    from settlement_impact.ui.watcher import InboxWatcher
    period_dir = tmp_path/"2026Q1"; period_dir.mkdir()
    batch = period_dir/"b.csv"; batch.write_text("a,b\n1,2\n",encoding="utf-8")
    w = InboxWatcher(tmp_path)
    first = w.scan_once()
    second = w.scan_once()
    assert len(first) == 1 and second == []
    assert w.processed_count() == 1

def test_watcher_ignores_unsupported_files(app, tmp_path):
    from settlement_impact.ui.watcher import InboxWatcher
    (tmp_path/"note.txt").write_text("x",encoding="utf-8")
    w = InboxWatcher(tmp_path)
    assert w.scan_once() == []
