import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from extraction_agent.extract import extract_fields


def test_altitude():
    f = extract_fields("descend and maintain four thousand").as_dict()
    assert f["altitude"] == 4000


def test_altitude_with_hundreds():
    f = extract_fields("maintain three thousand five hundred").as_dict()
    assert f["altitude"] == 3500


def test_heading():
    f = extract_fields("turn left heading two seven zero").as_dict()
    assert f["heading"] == 270


def test_runway_with_suffix():
    f = extract_fields("cleared to land runway one eight left").as_dict()
    assert f["runway"] == "18L"


def test_runway_plain():
    f = extract_fields("cleared to land runway zero nine").as_dict()
    assert f["runway"] == "09"


def test_frequency():
    f = extract_fields("contact tower on one one eight decimal three").as_dict()
    assert f["frequency"] == "118.3"


def test_squawk():
    f = extract_fields("squawk four five two one").as_dict()
    assert f["squawk"] == "4521"


def test_multiple_fields_in_one_line():
    f = extract_fields(
        "Cessna 412, descend and maintain four thousand, turn left heading two seven zero, squawk four five two one"
    ).as_dict()
    assert f == {"altitude": 4000, "heading": 270, "squawk": "4521"}


def test_no_fields():
    f = extract_fields("roger, good day").as_dict()
    assert f == {}
