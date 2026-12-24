"""
Speech-to-text module.

Uses faster-whisper (CTranslate2 Whisper implementation) to transcribe
ATC-style audio. Works on CPU (slower) or GPU (fast -- what Colab gives
you). Model size is configurable: "tiny"/"base" for quick local testing,
"small"/"medium" for better accuracy once you're on a Colab GPU.
"""
from pathlib import Path
from dataclasses import dataclass
from faster_whisper import WhisperModel

_MODEL_CACHE = {}


@dataclass
class Transcript:
    audio_path: str
    text: str
    segments: list  # list of (start, end, text)


def get_model(model_size: str = "base", device: str = "cpu", compute_type: str = "int8"):
    key = (model_size, device, compute_type)
    if key not in _MODEL_CACHE:
        _MODEL_CACHE[key] = WhisperModel(model_size, device=device, compute_type=compute_type)
    return _MODEL_CACHE[key]


def transcribe(audio_path: str, model_size: str = "base", device: str = "cpu",
                compute_type: str = "int8") -> Transcript:
    model = get_model(model_size, device, compute_type)
    segments, _info = model.transcribe(audio_path, language="en", beam_size=5)
    seg_list = []
    full_text_parts = []
    for seg in segments:
        seg_list.append((seg.start, seg.end, seg.text.strip()))
        full_text_parts.append(seg.text.strip())
    return Transcript(audio_path=audio_path, text=" ".join(full_text_parts), segments=seg_list)


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else None
    if path:
        t = transcribe(path)
        print(t.text)
