"""
Extraction agent.

Takes a raw transcript line (what the ASR produced for one transmission)
and pulls out structured ATC fields: altitude, heading, runway,
frequency, squawk.

Two layers, used together:
  1. Rule-based parser (regex + number-word mapping) -- covers standard
     ICAO phraseology reliably, needs no network/LLM, and is what makes
     this project runnable fully offline/on Colab without API keys.
  2. Optional LLM fallback (`llm_extract`) for a transmission the rules
     don't confidently parse -- phrasing varies more than a fixed grammar
     in real radio traffic. Wire in any LLM client in `_call_llm` when
     you have an API key; the pipeline works end-to-end without it.
"""
import re
from dataclasses import dataclass, field, asdict
from typing import Optional

WORDS_TO_DIGIT = {
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "niner": "9", "nine": "9",
}
DIGIT_WORDS_PATTERN = r"(?:zero|oh|one|two|three|four|five|six|seven|eight|niner|nine)"


def _words_to_number_string(text: str) -> str:
    """Replace a run of number-words with the concatenated digit string."""
    return "".join(WORDS_TO_DIGIT[w] for w in text.lower().split())


@dataclass
class ExtractedFields:
    altitude: Optional[int] = None
    heading: Optional[int] = None
    runway: Optional[str] = None
    frequency: Optional[str] = None
    squawk: Optional[str] = None
    raw_text: str = ""

    def as_dict(self):
        d = asdict(self)
        return {k: v for k, v in d.items() if v is not None and k != "raw_text"}


def _extract_altitude(text: str) -> Optional[int]:
    # "maintain four thousand five hundred" / "maintain four thousand"
    m = re.search(
        rf"(?:maintain|climb(?:ing)? to|descend(?:ing)? to|maintain)\s+"
        rf"((?:{DIGIT_WORDS_PATTERN}\s+)*{DIGIT_WORDS_PATTERN}\s+thousand(?:\s+(?:{DIGIT_WORDS_PATTERN}\s+)*{DIGIT_WORDS_PATTERN}\s+hundred)?)",
        text, re.IGNORECASE,
    )
    if not m:
        return None
    phrase = m.group(1).lower()
    thousands_part = re.search(rf"({DIGIT_WORDS_PATTERN}(?:\s+{DIGIT_WORDS_PATTERN})?)\s+thousand", phrase)
    hundreds_part = re.search(rf"thousand\s+({DIGIT_WORDS_PATTERN}(?:\s+{DIGIT_WORDS_PATTERN})?)\s+hundred", phrase)
    value = 0
    if thousands_part:
        value += int(_words_to_number_string(thousands_part.group(1))) * 1000
    if hundreds_part:
        value += int(_words_to_number_string(hundreds_part.group(1))) * 100
    return value


def _extract_heading(text: str) -> Optional[int]:
    m = re.search(
        rf"heading\s+((?:{DIGIT_WORDS_PATTERN}\s*){{3}})",
        text, re.IGNORECASE,
    )
    if not m:
        return None
    return int(_words_to_number_string(m.group(1)))


def _extract_runway(text: str) -> Optional[str]:
    m = re.search(
        rf"runway\s+((?:{DIGIT_WORDS_PATTERN}\s*){{2}})\s*(left|right|center)?",
        text, re.IGNORECASE,
    )
    if not m:
        return None
    digits = _words_to_number_string(m.group(1))
    suffix = {"left": "L", "right": "R", "center": "C"}.get((m.group(2) or "").lower(), "")
    return digits + suffix


def _extract_frequency(text: str) -> Optional[str]:
    m = re.search(
        rf"((?:{DIGIT_WORDS_PATTERN}\s*){{3}})\s*decimal\s*((?:{DIGIT_WORDS_PATTERN}\s*){{1,2}})",
        text, re.IGNORECASE,
    )
    if not m:
        return None
    whole = _words_to_number_string(m.group(1))
    dec = _words_to_number_string(m.group(2))
    return f"{whole}.{dec}"


def _extract_squawk(text: str) -> Optional[str]:
    m = re.search(
        rf"squawk\s+((?:{DIGIT_WORDS_PATTERN}\s*){{4}})",
        text, re.IGNORECASE,
    )
    if not m:
        return None
    return _words_to_number_string(m.group(1))


def rule_based_extract(text: str) -> ExtractedFields:
    return ExtractedFields(
        altitude=_extract_altitude(text),
        heading=_extract_heading(text),
        runway=_extract_runway(text),
        frequency=_extract_frequency(text),
        squawk=_extract_squawk(text),
        raw_text=text,
    )


def _call_llm(text: str) -> Optional[dict]:
    """
    Stub for an LLM-based structured extractor, used when the rule-based
    parser finds nothing and the line still looks like it contains ATC
    content. Wire this to any LLM API you have a key for (OpenAI,
    Anthropic, etc.) and have it return a JSON dict with the same keys
    as ExtractedFields. Returns None when no client is configured, in
    which case the rule-based result (possibly empty) is used as-is.
    """
    return None


def extract_fields(text: str) -> ExtractedFields:
    result = rule_based_extract(text)
    if not result.as_dict():
        llm_result = _call_llm(text)
        if llm_result:
            for k, v in llm_result.items():
                if hasattr(result, k):
                    setattr(result, k, v)
    return result


if __name__ == "__main__":
    import sys
    sample = sys.argv[1] if len(sys.argv) > 1 else (
        "Cessna 412 Alpha Bravo, descend and maintain four thousand, turn left heading two seven zero"
    )
    print(extract_fields(sample))
