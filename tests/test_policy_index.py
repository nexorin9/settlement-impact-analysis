"""T39 制度条款索引：召回 / 解析失败错误码 / 原文可回溯。"""
from pathlib import Path
from settlement_impact.dictionaries.policy_index import parse_policy_csv, build_index, search

FIX = Path(__file__).parent/"fixtures"/"policy"/"hospital_policy.csv"

def test_parse_clauses():
    report = parse_policy_csv(FIX)
    assert len(report.clauses) == 2
    assert len(report.failures) == 1 and "POLICY_PARSE_FAILED" in report.failures[0][2]

def test_clause_fields_complete():
    clauses, rep = build_index(FIX.parent)
    c = clauses[0]
    assert c.clause_no and c.doc_no and c.text and c.scope
    assert ":" in c.source_file  # 可回溯到来源文件与行号

def test_search_by_keyword_and_scope():
    clauses, _ = build_index(FIX.parent)
    hit = search(clauses, keyword="原始行", scope="全科室")
    assert len(hit) == 1
    assert search(clauses, keyword="不存在的词") == []

def test_missing_columns_recorded():
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write("foo,bar\n1,2\n"); name=f.name
    rep = parse_policy_csv(name)
    assert rep.failures and "缺列" in rep.failures[0][2]
