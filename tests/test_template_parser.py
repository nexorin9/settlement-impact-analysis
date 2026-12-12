"""T30 章节队列：slug/order/depth 正确 + 稳定 + ReDoS 安全。"""
import time
import pytest
from settlement_impact.report.template_parser import (
    parse_template_sections, DEFAULT_TEMPLATE, _build_slug, TemplateSecurityError,
)

def test_parse_sections():
    secs = parse_template_sections(DEFAULT_TEMPLATE)
    assert secs[0].title.startswith("医保清算差异")
    assert "本期概况" in secs[1].title
    assert secs[1].depth == 2 and secs[2].depth == 3
    assert [s.order for s in secs] == list(range(1, len(secs)+1))

def test_section_no_extracted():
    secs = parse_template_sections(DEFAULT_TEMPLATE)
    assert secs[1].section_no == "1"

def test_slug_stable_and_safe():
    assert _build_slug("本期概况") == _build_slug("本期概况")
    assert "/" not in _build_slug("A/B 测试")
    assert _build_slug("!!!").startswith("sec-")

def test_redos_malicious_template_fast():
    evil = "# " + "a"*1990 + "\n" + ("#" * 6) + " x\n"
    start = time.monotonic()
    secs = parse_template_sections(evil)
    assert time.monotonic() - start < 2  # 无灾难性回溯

def test_overlong_line_rejected():
    with pytest.raises(TemplateSecurityError):
        parse_template_sections("# " + "a"*3000)
