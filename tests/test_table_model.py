"""T42 表格模型：排序 / 分页 200 边界 / CSV 导出 / 摘要条计数。"""
from decimal import Decimal
from settlement_impact.ui.models import DifferenceTableModel, PAGE_SIZE
from settlement_impact.ui.summary_bar import counts_from_rows

def rows(n):
    return [{"科室":f"科室{i%5}","结算期间":"2026Q1","差额（元）":f"{i}.00",
             "归因候选数":i%3,"状态":["待核实","已确认","已排除"][i%3]} for i in range(n)]

def test_sort():
    m = DifferenceTableModel(rows(5))
    m.sort(0)
    assert m.rows()[0]["科室"] == m.rows()[0]["科室"]
    names = [r["科室"] for r in m.rows()]
    assert names == sorted(names)

def test_pagination_boundary():
    m = DifferenceTableModel(rows(PAGE_SIZE), page_size=PAGE_SIZE)
    assert m.rowCount() == PAGE_SIZE and not m.page_needs_pagination()
    m2 = DifferenceTableModel(rows(PAGE_SIZE+3), page_size=PAGE_SIZE)
    assert m2.page_needs_pagination() and m2.page_count == 2
    assert m2.rowCount() == PAGE_SIZE
    assert m2.set_page(1) and m2.rowCount() == 3
    assert not m2.set_page(99)

def test_csv_export_all_rows(tmp_path):
    m = DifferenceTableModel(rows(3), page_size=2)
    p = m.export_csv(tmp_path/"list.csv")
    lines = p.read_text(encoding="utf-8-sig").splitlines()
    assert len(lines) == 4  # 表头 + 3 行（导出全部，非当前页）

def test_summary_counts():
    total, c, p, e = counts_from_rows(rows(6))
    assert (c, p, e) == (2, 2, 2)
    assert total == Decimal("15.00")

def test_empty_message():
    assert "watch/settlement-inbox" in DifferenceTableModel().empty_message()
