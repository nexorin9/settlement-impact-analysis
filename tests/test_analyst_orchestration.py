"""T25 三分析员并行 + 50 条护栏。"""
from settlement_impact.analysts.base import AnalysisNote, deduplicate_and_compress, MAX_CLUSTERED_RESULTS
from settlement_impact.analysts.orchestrator import run_analysts

def test_three_analysts_produce_three_notes():
    result = run_analysts([{"case_id":"C1","input":{"病组码":"CV13"}}])
    assert result.analyst_count == 3
    assert len(result.notes) == 3
    assert set(result.per_analyst) == {"financial","clinical","policy"}

def test_50_item_cap_truncates_explicitly():
    notes = [AnalysisNote("financial", f"C{i}", "x", (f"anchor-{i}",)) for i in range(60)]
    result = deduplicate_and_compress(notes)
    assert result.total == MAX_CLUSTERED_RESULTS
    assert result.truncated == 10

def test_same_anchor_dedup_records_reference_count():
    notes = [
        AnalysisNote("financial","C1","x",("shared",)),
        AnalysisNote("clinical","C1","y",("shared",)),
    ]
    result = deduplicate_and_compress(notes)
    assert result.total == 1
    assert result.reference_counts["shared"] == 2
