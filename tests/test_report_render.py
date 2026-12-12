"""T13 IR 校验 + HTML 渲染 + CSV 导出。"""
import pytest
from settlement_impact.canonical import EvidenceAnchor
from settlement_impact.gateway.robust_json import RobustJSONParser
from settlement_impact.report.ir import IRDocument, IRSection, validate_ir, IRInvalidError
from settlement_impact.report.renderer import render_html, export_csv, render_to_file

def anchors():
    return [EvidenceAnchor("settlement_row","结算清单原始行","f.xlsx","第6行","原始行摘录"),
            EvidenceAnchor("policy_clause","制度条款原文","医保办发〔2021〕34号","§1","条款摘录")]

def test_valid_ir_renders_html():
    doc = IRDocument("经营分析会材料", [IRSection("overview",1,2,"本期概况",anchors(),"待核实")])
    html = render_html(doc)
    assert "<table>" in html and "结算清单原始行" in html and "第6行" in html

def test_missing_anchor_blocked():
    doc = IRDocument("材料", [IRSection("s",1,2,"无依据章",(),"待核实")])
    ok, errors = validate_ir(doc)
    assert not ok and any("IR_INVALID" in e for e in errors)
    with pytest.raises(IRInvalidError):
        render_html(doc)

def test_confirmed_and_pending_separated():
    doc = IRDocument("材料", [
        IRSection("c",1,2,"已确认",anchors(),"已确认"),
        IRSection("p",2,2,"待核实",anchors(),"待核实"),
    ])
    html = render_html(doc)
    assert "state-已确认" in html and "state-待核实" in html

def test_diff_ref_clickable():
    doc = IRDocument("材料", [IRSection("s",1,2,"差异",anchors(),"待核实",diff_refs=("settlement_row#L1",))])
    assert "diff-ref" in render_html(doc)

def test_bad_json_repaired():
    r = RobustJSONParser().parse('{"title": "x",}')
    assert r.value == {"title":"x"}

def test_csv_export(tmp_path):
    p = export_csv([["L1","100.00"]], ["流水号","金额"], tmp_path/"list.csv")
    assert p.exists() and "流水号" in p.read_text(encoding="utf-8-sig")

def test_render_to_file(tmp_path):
    doc = IRDocument("材料", [IRSection("s",1,2,"章",anchors(),"已确认")])
    p = render_to_file(doc, tmp_path/"m.html")
    assert p.exists() and "<html" in p.read_text(encoding="utf-8")
