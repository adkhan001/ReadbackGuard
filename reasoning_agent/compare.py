"""
Reasoning / comparison agent.

Given the extracted fields of a controller instruction and the following
pilot readback, decides:
  - MATCH      : every field the controller mentioned was read back correctly
  - MISMATCH   : at least one field was read back with a different value
  - INCOMPLETE : the pilot omitted a field the controller gave (no readback
                 of it at all)
  - NO_READBACK: the pilot transmission contained none of the expected fields

Produces a plain-language explanation and a severity rating, which is
what the dashboard and the alerting module show.
"""
from dataclasses import dataclass

SEVERITY_BY_FIELD = {
    "altitude": "high",     # wrong altitude -> separation/collision risk
    "heading": "high",
    "runway": "high",       # wrong runway -> runway incursion risk
    "squawk": "medium",
    "frequency": "low",     # wrong frequency -> lost comms, recoverable
}

FIELD_LABELS = {
    "altitude": "altitude",
    "heading": "heading",
    "runway": "runway assignment",
    "frequency": "frequency",
    "squawk": "squawk code",
}


@dataclass
class ComparisonResult:
    verdict: str  # MATCH | MISMATCH | INCOMPLETE | NO_READBACK
    severity: str  # low | medium | high | none
    explanation: str
    mismatched_fields: list
    missing_fields: list


def compare(instruction_fields: dict, readback_fields: dict) -> ComparisonResult:
    if not instruction_fields:
        return ComparisonResult("MATCH", "none", "No ATC-relevant fields were present in the instruction.", [], [])

    if not readback_fields:
        return ComparisonResult(
            "NO_READBACK", "high",
            f"Controller issued {', '.join(FIELD_LABELS[f] for f in instruction_fields)}, "
            f"but no readback of any field was detected from the pilot.",
            [], list(instruction_fields.keys()),
        )

    mismatched = []
    missing = []
    for field_name, expected_value in instruction_fields.items():
        if field_name not in readback_fields:
            missing.append(field_name)
        elif str(readback_fields[field_name]) != str(expected_value):
            mismatched.append((field_name, expected_value, readback_fields[field_name]))

    if not mismatched and not missing:
        return ComparisonResult("MATCH", "none", "Readback matches the instruction on every field.", [], [])

    parts = []
    worst_severity = "low"
    severity_rank = {"low": 0, "medium": 1, "high": 2}

    for field_name, expected, got in mismatched:
        label = FIELD_LABELS[field_name]
        parts.append(f"controller said {label} {expected}, pilot read back {got}")
        sev = SEVERITY_BY_FIELD.get(field_name, "medium")
        if severity_rank[sev] > severity_rank[worst_severity]:
            worst_severity = sev

    for field_name in missing:
        label = FIELD_LABELS[field_name]
        parts.append(f"{label} was given by the controller but not read back by the pilot")
        sev = SEVERITY_BY_FIELD.get(field_name, "medium")
        if severity_rank[sev] > severity_rank[worst_severity]:
            worst_severity = sev

    verdict = "MISMATCH" if mismatched else "INCOMPLETE"
    explanation = "; ".join(parts) + "."
    return ComparisonResult(verdict, worst_severity, explanation, mismatched, missing)


if __name__ == "__main__":
    instr = {"altitude": 4000, "heading": 270}
    rb_ok = {"altitude": 4000, "heading": 270}
    rb_bad = {"altitude": 3000, "heading": 270}
    rb_incomplete = {"altitude": 4000}
    print(compare(instr, rb_ok))
    print(compare(instr, rb_bad))
    print(compare(instr, rb_incomplete))
