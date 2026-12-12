"""T40 可观测性：JSON 日志 / 运行摘要计数 / 错误码字典覆盖。"""
import json
from settlement_impact.errors import Issue
from settlement_impact.observability import (
    error_code_dictionary, make_summary, write_json_line, assert_error_codes_covered,
)

def test_error_dictionary_complete_with_advice():
    d = error_code_dictionary()
    for code in ("DB_UNREACHABLE","MISSING_BASIS","GUARD_BLOCKED","MODEL_JSON_UNPARSEABLE","IR_INVALID"):
        assert code in d and d[code]["meaning"] and d[code]["advice"]

def test_summary_counts_match():
    states = ["待核实","已确认","待核实","待核实"]
    issues = [Issue("DB_UNREACHABLE","x"), Issue("DB_UNREACHABLE","y"), Issue("MISSING_COLUMN","z")]
    s = make_summary("B1", states, issues, 120)
    assert s.processed == 4 and s.state_counts["待核实"] == 3
    assert s.failed == 3 and s.error_breakdown["DB_UNREACHABLE"] == 2

def test_json_line_valid(tmp_path):
    s = make_summary("B1", ["待核实"], [Issue("MISSING_COLUMN","x")], 10)
    p = write_json_line(s, tmp_path/"logs")
    line = json.loads(p.read_text(encoding="utf-8").splitlines()[-1])
    assert line["batch"] == "B1" and "error_breakdown" in line

def test_all_used_codes_covered():
    used = ["DB_UNREACHABLE","COLUMN_RENAMED","DB_NO_PERMISSION","DECODE_ERROR","MISSING_COLUMN",
            "COERCION_FAILED","SQL_NOT_ALLOWED","VENDOR_ERROR_CODE","VENDOR_TIMEOUT","PARTIAL_OK",
            "MISSING_BASIS","ILLEGAL_TRANSITION","GUARD_BLOCKED","MODEL_TIMEOUT","MODEL_5XX",
            "MODEL_4XX","MODEL_JSON_UNPARSEABLE","PROBE_PLAN_INVALID","IR_INVALID","POLICY_PARSE_FAILED"]
    assert assert_error_codes_covered(used) == []
