import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from reasoning_agent.compare import compare


def test_exact_match():
    r = compare({"altitude": 4000}, {"altitude": 4000})
    assert r.verdict == "MATCH"
    assert r.severity == "none"


def test_wrong_altitude_is_high_severity_mismatch():
    r = compare({"altitude": 4000}, {"altitude": 3000})
    assert r.verdict == "MISMATCH"
    assert r.severity == "high"
    assert "altitude" in r.explanation


def test_wrong_frequency_is_low_severity():
    r = compare({"frequency": "118.3"}, {"frequency": "121.5"})
    assert r.verdict == "MISMATCH"
    assert r.severity == "low"


def test_missing_field_is_incomplete():
    r = compare({"altitude": 4000, "heading": 270}, {"altitude": 4000})
    assert r.verdict == "INCOMPLETE"
    assert "heading" in r.missing_fields


def test_no_readback_at_all():
    r = compare({"altitude": 4000}, {})
    assert r.verdict == "NO_READBACK"
    assert r.severity == "high"


def test_instruction_with_no_relevant_fields():
    r = compare({}, {"altitude": 4000})
    assert r.verdict == "MATCH"
    assert r.severity == "none"


def test_multiple_mismatches_take_highest_severity():
    r = compare({"altitude": 4000, "frequency": "118.3"}, {"altitude": 3000, "frequency": "121.5"})
    assert r.verdict == "MISMATCH"
    assert r.severity == "high"  # altitude (high) beats frequency (low)
