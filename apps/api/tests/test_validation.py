import pandas as pd

from app.analytics.validation import validate_frame
from app.services.event_reader import inspect_source_preview, read_source


def test_validation_counts_and_canonical_fields():
    frame=pd.DataFrame({"ticket":["A","A","B"],"event":["Created","Resolved","Created"],
                        "when":["2026-01-01T00:00:00Z","2026-01-01T02:00:00Z","bad-time"]})
    canonical,report=validate_frame(frame,{"case_id":"ticket","activity":"event","timestamp":"when","confirm_timezone":True})
    assert report["source_rows"]==3
    assert report["accepted_rows"]==2
    assert report["rejected_rows"]==1
    assert "case_ref" in canonical.columns
    assert report["status"]=="ready_with_caveats"


def test_pure_defusedxml_xes_ingestion_without_pm4py():
    xes_bytes = b"""<?xml version="1.0" encoding="UTF-8"?>
    <log xes.version="1.0">
      <trace>
        <string key="concept:name" value="INC-XES-1"/>
        <event>
          <string key="concept:name" value="Ticket Created"/>
          <date key="time:timestamp" value="2026-08-01T00:00:00Z"/>
          <string key="org:group" value="Service Desk"/>
        </event>
        <event>
          <string key="concept:name" value="Resolved"/>
          <date key="time:timestamp" value="2026-08-01T03:00:00Z"/>
          <string key="org:group" value="Database Team"/>
        </event>
      </trace>
    </log>
    """
    frame = read_source(xes_bytes, "xes")
    assert len(frame) == 2
    prev = inspect_source_preview(xes_bytes, "xes")
    assert prev["preset_detected"] == "bpi_2013"
    assert prev["suggested_mapping"]["case_id"] == "case:concept:name"
    assert prev["suggested_mapping"]["activity"] == "concept:name"
    assert prev["suggested_mapping"]["timestamp"] == "time:timestamp"
