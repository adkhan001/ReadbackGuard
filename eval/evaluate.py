"""Evaluation runner for ReadbackGuard.

Runs the extraction and reasoning stages against the labeled manifest.
Use --use-asr to include the faster-whisper transcription stage.
"""
import argparse
import json
import time
from pathlib import Path

from extraction_agent.extract import extract_fields
from reasoning_agent.compare import compare

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "labels" / "ground_truth.json"
RESULTS = ROOT / "eval" / "results.json"


def load_ground_truth():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def predicted_label(verdict):
    return {
        "MATCH": "correct",
        "MISMATCH": "mismatch",
        "INCOMPLETE": "incomplete",
        "NO_READBACK": "incomplete",
    }[verdict]


def run(use_asr=False, model_size="base"):
    samples = load_ground_truth()
    transcribe = None
    if use_asr:
        from asr.transcribe import transcribe as transcribe_audio
        transcribe = transcribe_audio

    results = []
    timings = []
    for sample in samples:
        start = time.perf_counter()
        if transcribe:
            instruction_text = transcribe(
                str(ROOT / sample["instruction_audio"]), model_size=model_size
            ).text
            readback_text = transcribe(
                str(ROOT / sample["readback_audio"]), model_size=model_size
            ).text
        else:
            instruction_text = sample["instruction_text"]
            readback_text = sample["readback_text"]

        instruction_fields = extract_fields(instruction_text).as_dict()
        readback_fields = extract_fields(readback_text).as_dict()
        comparison = compare(instruction_fields, readback_fields)
        elapsed = time.perf_counter() - start
        timings.append(elapsed)
        results.append({
            "id": sample["id"],
            "true_label": sample["label"],
            "pred_label": predicted_label(comparison.verdict),
            "verdict": comparison.verdict,
            "severity": comparison.severity,
            "explanation": comparison.explanation,
            "true_error_field": sample.get("error_field"),
        })

    positive = [r for r in results if r["true_label"] != "correct"]
    negative = [r for r in results if r["true_label"] == "correct"]
    summary = {
        "n_samples": len(results),
        "detection_rate": round(
            sum(r["pred_label"] != "correct" for r in positive) / len(positive), 3
        ) if positive else float("nan"),
        "false_positive_rate": round(
            sum(r["pred_label"] != "correct" for r in negative) / len(negative), 3
        ) if negative else float("nan"),
        "exact_label_match_rate": round(
            sum(r["true_label"] == r["pred_label"] for r in results) / len(results), 3
        ) if results else float("nan"),
        "avg_processing_time_sec": round(sum(timings) / len(timings), 4) if timings else 0,
        "mode": "with_asr" if transcribe else "text_only (ASR bypassed)",
    }
    RESULTS.write_text(
        json.dumps({"summary": summary, "results": results}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    print(f"Full results written to {RESULTS}")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--use-asr", action="store_true")
    parser.add_argument("--model-size", default="base")
    args = parser.parse_args()
    run(use_asr=args.use_asr, model_size=args.model_size)
