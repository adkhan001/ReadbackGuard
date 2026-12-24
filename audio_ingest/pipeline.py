"""
End-to-end pipeline: loads a manifest of instruction/readback audio pairs,
runs ASR (or uses pre-existing text, for offline testing), extracts fields,
compares them, and writes out a list of "incidents" -- one record per
exchange with everything the dashboard needs to show.

This is the single entry point both eval/evaluate.py and dashboard/app.py
build on, and the one you'd extend for a live/streaming source later
(e.g. reading from a LiveATC audio stream instead of a static manifest).
"""
import json
import time
from pathlib import Path

from extraction_agent.extract import extract_fields
from reasoning_agent.compare import compare

ROOT = Path(__file__).parent.parent


def process_manifest(manifest_path: str = None, use_asr: bool = False, model_size: str = "base"):
    manifest_path = manifest_path or (ROOT / "data" / "labels" / "ground_truth.json")
    samples = json.loads(Path(manifest_path).read_text())

    if use_asr:
        from asr.transcribe import transcribe

    incidents = []
    for s in samples:
        t0 = time.time()
        if use_asr:
            instr_text = transcribe(str(ROOT / s["instruction_audio"]), model_size=model_size).text
            readback_text = transcribe(str(ROOT / s["readback_audio"]), model_size=model_size).text
        else:
            instr_text = s["instruction_text"]
            readback_text = s["readback_text"]

        instr_fields = extract_fields(instr_text).as_dict()
        readback_fields = extract_fields(readback_text).as_dict()
        result = compare(instr_fields, readback_fields)
        elapsed = time.time() - t0

        incidents.append({
            "id": s["id"],
            "callsign": s.get("callsign", ""),
            "instruction_audio": s.get("instruction_audio"),
            "readback_audio": s.get("readback_audio"),
            "instruction_text": instr_text,
             readback_text": readback_text,
            "instruction_fields": instr_fields,
            "readback_fields": readback_fields,
            "verdict": result.verdict,
            "severity": result.severity,
            "explanation": result.explanation,
            "processing_time_sec": round(elapsed, 4),
        })

    out_path = ROOT / "data" / "incidents.json"
    out_path.write_text(json.dumps(incidents, indent=2))
    return incidents


if __name__ == "__main__":
    incidents = process_manifest()
    flagged = [i for i in incidents if i["verdict"] != "MATCH"]
    print(f"Processed {len(incidents)} exchanges, flagged {len(flagged)} as non-matching.")
