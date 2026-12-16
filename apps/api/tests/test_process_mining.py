import pandas as pd

from app.analytics.process_mining import discover_process


def test_directly_follows_and_variants():
    frame=pd.DataFrame({"case_ref":["a","a","b","b"],"activity":["Created","Resolved","Created","Triage"],
        "timestamp":pd.to_datetime(["2026-01-01T00:00:00Z","2026-01-01T02:00:00Z","2026-01-02T00:00:00Z","2026-01-02T00:30:00Z"],utc=True)})
    result=discover_process(frame)
    assert result["summary"]["case_count"]==2
    assert result["summary"]["event_count"]==4
    assert any(e["source"]=="Created" for e in result["process"]["edges"])
    assert len(result["variants"])==2
