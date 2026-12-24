"""
Generates a synthetic ATC instruction/readback dataset for ReadbackGuard.

Each sample is one exchange: a controller instruction + a pilot readback.
We synthesize audio for both lines with espeak (offline TTS, no network
needed), and write ground-truth labels describing the structured fields
and whether the readback is CORRECT, MISMATCH (wrong value) or
INCOMPLETE (missing a field).

This stands in for real archived ATC audio (e.g. LiveATC.net), which this
sandbox cannot download. Swap data/raw_audio/*.wav for real recordings
later without changing anything downstream -- the rest of the pipeline
only cares about audio files + a manifest.
"""
import json
import random
import subprocess
from pathlib import Path

random.seed(42)

ROOT = Path(__file__).parent
AUDIO_DIR = ROOT / "raw_audio"
LABELS_DIR = ROOT / "labels"
AUDIO_DIR.mkdir(exist_ok=True, parents=True)
LABELS_DIR.mkdir(exist_ok=True, parents=True)

CALLSIGNS = ["Cessna 412 Alpha Bravo", "Airbus 3201", "United 772", "Skyline 44", "Piper 9 Golf Charlie"]
RUNWAYS = ["09", "27", "14", "32", "18L", "36R"]
FREQS = ["121.5", "118.3", "124.9", "119.7"]
SQUAWKS = ["4521", "7000", "2345", "6612"]

FIELD_TYPES = ["altitude", "heading", "runway", "frequency", "squawk"]


def say(text, altitude=None):
    if altitude is not None:
        pass
    return text


def num_to_words_altitude(ft):
    # "4,000" -> "four thousand"
    thousands = ft // 1000
    hundreds = (ft % 1000) // 100
    words_map = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
                 6: "six", 7: "seven", 8: "eight", 9: "nine"}
    out = f"{words_map.get(thousands, str(thousands))} thousand"
    if hundreds:
        out += f" {words_map.get(hundreds, str(hundreds))} hundred"
    return out


def heading_words(hdg):
    digits = f"{hdg:03d}"
    words_map = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
                 "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}
    return " ".join(words_map[d] for d in digits)


def runway_words(rw):
    letters = {"L": "left", "R": "right", "C": "center"}
    num = "".join(c for c in rw if c.isdigit())
    suf = "".join(c for c in rw if c.isalpha())
    words_map = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
                 "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}
    out = " ".join(words_map[d] for d in num)
    if suf:
        out += " " + letters.get(suf, suf)
    return out


def freq_words(f):
    whole, dec = f.split(".")
    words_map = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
                 "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}
    return " ".join(words_map[d] for d in whole) + " decimal " + " ".join(words_map[d] for d in dec)


def squawk_words(s):
    words_map = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
                 "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}
    return " ".join(words_map[d] for d in s)


def build_instruction(fields):
    parts = []
    if "altitude" in fields:
        parts.append(f"descend and maintain {num_to_words_altitude(fields['altitude'])}")
    if "heading" in fields:
        parts.append(f"turn left heading {heading_words(fields['heading'])}")
    if "runway" in fields:
        parts.append(f"cleared to land runway {runway_words(fields['runway'])}")
    if "frequency" in fields:
        parts.append(f"contact tower on {freq_words(fields['frequency'])}")
    if "squawk" in fields:
        parts.append(f"squawk {squawk_words(fields['squawk'])}")
    return f"{random.choice(CALLSIGNS)}, " + ", ".join(parts)


def build_readback(fields, callsign):
    parts = []
    if "altitude" in fields:
        parts.append(f"descend and maintain {num_to_words_altitude(fields['altitude'])}")
    if "heading" in fields:
        parts.append(f"turn left heading {heading_words(fields['heading'])}")
    if "runway" in fields:
        parts.append(f"cleared to land runway {runway_words(fields['runway'])}")
    if "frequency" in fields:
        parts.append(f"contact tower {freq_words(fields['frequency'])}")
    if "squawk" in fields:
        parts.append(f"squawk {squawk_words(fields['squawk'])}")
    return ", ".join(parts) + f", {callsign}"


def random_fields():
    n = random.randint(1, 2)
    chosen = random.sample(FIELD_TYPES, n)
    fields = {}
    for f in chosen:
        if f == "altitude":
            fields[f] = random.choice([2000, 3000, 4000, 5000, 6000, 7000])
        elif f == "heading":
            fields[f] = random.choice([90, 180, 270, 360, 120, 240])
        elif f == "runway":
            fields[f] = random.choice(RUNWAYS)
        elif f == "frequency":
            fields[f] = random.choice(FREQS)
        elif f == "squawk":
            fields[f] = random.choice(SQUAWKS)
    return fields


def corrupt_fields(fields):
    """Return a modified copy of fields representing what the pilot WRONGLY reads back."""
    corrupted = dict(fields)
    key = random.choice(list(fields.keys()))
    if key == "altitude":
        corrupted[key] = fields[key] + random.choice([-1000, 1000, 2000])
    elif key == "heading":
        corrupted[key] = (fields[key] + random.choice([-90, 90, 180])) % 360
    elif key == "runway":
        corrupted[key] = random.choice([r for r in RUNWAYS if r != fields[key]])
    elif key == "frequency":
        corrupted[key] = random.choice([f for f in FREQS if f != fields[key]])
    elif key == "squawk":
        corrupted[key] = random.choice([s for s in SQUAWKS if s != fields[key]])
    return corrupted, key


def tts(text, out_path, voice_speed=150):
    subprocess.run(
        ["espeak", "-s", str(voice_speed), "-w", str(out_path), text],
        check=True, capture_output=True,
    )


def main(n_samples=40):
    manifest = []
    label_types = (["correct"] * 2) + (["mismatch"] * 2) + ["incomplete"]

    for i in range(n_samples):
        fields = random_fields()
        callsign = random.choice(CALLSIGNS)
        instruction_text = build_instruction(fields)
        label_type = random.choice(label_types)

        wrong_field = None
        if label_type == "correct":
            readback_fields = fields
            readback_text = build_readback(readback_fields, callsign)
        elif label_type == "mismatch":
            readback_fields, wrong_field = corrupt_fields(fields)
            readback_text = build_readback(readback_fields, callsign)
        else:  # incomplete: drop one field from the readback
            if len(fields) > 1:
                drop_key = random.choice(list(fields.keys()))
                readback_fields = {k: v for k, v in fields.items() if k != drop_key}
                wrong_field = drop_key
            else:
                readback_fields = {}
                wrong_field = list(fields.keys())[0]
            readback_text = build_readback(readback_fields, callsign) if readback_fields else f"roger, {callsign}"

        sample_id = f"sample_{i:03d}"
        instr_wav = AUDIO_DIR / f"{sample_id}_instruction.wav"
        readback_wav = AUDIO_DIR / f"{sample_id}_readback.wav"
        tts(instruction_text, instr_wav)
        tts(readback_text, readback_wav)

        manifest.append({
            "id": sample_id,
            "instruction_audio": str(instr_wav.relative_to(ROOT)),
            "readback_audio": str(readback_wav.relative_to(ROOT)),
            "instruction_text": instruction_text,
            "readback_text": readback_text,
            "instruction_fields": fields,
            "readback_fields": readback_fields,
            "label": label_type,          # correct | mismatch | incomplete
            "error_field": wrong_field,    # which field was wrong/missing, if any
            "callsign": callsign,
        })

    out_file = LABELS_DIR / "ground_truth.json"
    out_file.write_text(json.dumps(manifest, indent=2))
    print(f"Wrote {len(manifest)} samples to {out_file}")
    counts = {}
    for m in manifest:
        counts[m["label"]] = counts.get(m["label"], 0) + 1
    print("Label distribution:", counts)


if __name__ == "__main__":
    main()
