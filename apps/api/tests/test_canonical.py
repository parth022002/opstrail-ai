import pandas as pd

from app.analytics.canonical import to_canonical


def test_naive_timestamps_respect_confirmed_timezone():
    frame = pd.DataFrame({"case":["X1"],"step":["Created"],"time":["2026-01-01 10:00:00"]})
    events = to_canonical(frame,{"case_id":"case","activity":"step","timestamp":"time","timezone":"Asia/Kolkata"})
    assert str(events.timestamp.iloc[0]) == "2026-01-01 04:30:00+00:00"

def test_resource_value_is_pseudonymised():
    frame = pd.DataFrame({"case":["X1"],"step":["Created"],"time":["2026-01-01T00:00:00Z"],"agent":["Real Person Name"]})
    events = to_canonical(frame,{"case_id":"case","activity":"step","timestamp":"time","resource":"agent"})
    assert "Real Person Name" not in str(events.to_dict())
    assert str(events.resource.iloc[0]).startswith("RESOURCE-")
