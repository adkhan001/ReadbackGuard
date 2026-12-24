# ReadbackGuard

An autonomous AI agent that listens to air traffic control (ATC) radio
communication, transcribes it, and automatically checks whether the
pilot's **readback** matches the controller's instruction — altitude,
heading, runway, frequency and squawk code — flagging any mismatch,
omission, or missing readback with a plain-language explanation.

ReadbackGuard explores an additional automated cross-check for a known ATC
communication challenge. This project is a research prototype, **not** a
certified safety tool, and is not intended for use in live operational ATC.

## Why this exists

Verifying that a readback matches an instruction currently relies
entirely on a human controller's attention, with no automated
cross-check at most towers. ReadbackGuard is an additional, tireless
safety layer: it doesn't replace the controller, it watches alongside
them and raises a flag the instant something doesn't match.

## Architecture

```
audio (wav)
   │
   ▼
┌─────────────────┐   ┌──────────────────────┐   ┌────────────────────┐
│  ASR             │──▶│  Extraction agent     │──▶│ Reasoning agent     │
│  (faster-whisper)│   │  (regex + LLM fallback)│   │ (compares fields,   │
└─────────────────┘   └──────────────────────┘   │  rates severity)    │
                                                   └──────────┬─────────┘
                                                              ▼
                                                   ┌─────────────────────┐
                                                   │ Review dashboard     │
                                                   │ (Streamlit)          │
                                                   └─────────────────────┘
```

| Component | File | What it does |
|---|---|---|
| Audio ingestion / orchestration | `audio_ingest/pipeline.py` | Loads a manifest of instruction/readback audio pairs, runs the full pipeline, writes `data/incidents.json` |
| Speech-to-text | `asr/transcribe.py` | Transcribes audio with faster-whisper (CPU or GPU) |
| Extraction agent | `extraction_agent/extract.py` | Parses a transcript line into structured fields: altitude, heading, runway, frequency, squawk. Rule-based parser (ICAO phraseology) + optional LLM fallback hook |
| Reasoning agent | `reasoning_agent/compare.py` | Compares instruction vs. readback fields, classifies MATCH / MISMATCH / INCOMPLETE / NO_READBACK, assigns severity, writes a plain-language explanation |
| Dashboard | `dashboard/app.py` | Streamlit UI: lists exchanges, filters by severity/flagged, plays audio, shows reasoning |
| Evaluation | `eval/evaluate.py` | Runs the pipeline against labeled ground truth, reports detection rate / false-positive rate / processing time |
| Dataset generator | `data/generate_dataset.py` | Synthesizes a labeled ATC exchange dataset offline (see note below) |

## About the dataset

Real archived ATC recordings (e.g. from LiveATC.net) couldn't be
downloaded from the sandbox this project was first built in — no
general internet access there, only package registries. So
`data/generate_dataset.py` synthesizes 40 labeled instruction/readback
exchanges using standard ICAO phraseology templates and offline
text-to-speech (`espeak`), covering all five field types and three
label categories (`correct`, `mismatch`, `incomplete`), with the exact
ground truth saved in `data/labels/ground_truth.json`.

**This is a stand-in, not the final dataset.** The generated WAV samples
are included under `data/raw_audio/`. Run `python data/generate_dataset.py`
to recreate the synthetic set or change `n_samples` for broader coverage.
The Colab notebook installs `espeak` automatically.
The moment you have real internet access (Colab, your own machine), you can:
- Replace/extend `data/raw_audio/` with real archived ATC clips and a
  matching manifest entry, or
- Re-run `generate_dataset.py` with a larger `n_samples` for more
  synthetic coverage.

The rest of the pipeline doesn't care where the audio came from — it
only needs a manifest shaped like `ground_truth.json`.

## Running it

### Quick local test (no ASR, no GPU needed)
This verifies the extraction + reasoning agents directly against the
ground-truth **text** (bypassing transcription), which is what could be
fully verified offline:
```bash
pip install -r requirements.txt
python data/generate_dataset.py      # (re)generate the synthetic dataset
python -m eval.evaluate              # text-only mode
python -m audio_ingest.pipeline      # writes data/incidents.json
streamlit run dashboard/app.py
```

### Full pipeline with real ASR (Colab)
Open `notebooks/ReadbackGuard_Colab.ipynb` in Google Colab (GPU runtime)
and run top to bottom. The notebook already points to this repository; it
installs dependencies, regenerates the synthetic audio, runs Whisper
transcription, evaluates against ground truth, and launches the dashboard
via ngrok.

## Evaluation results (text-only baseline, no ASR)

The evaluation script writes `eval/results.json` when run. The baseline figures below refer to the 40-sample synthetic set:

| Metric | Value |
|---|---|
| Detection rate | 100% |
| False-positive rate | 0% |
| Avg. processing time / exchange | <1ms |

These numbers isolate the extraction + reasoning agents from ASR noise
and are expected to be close to perfect, since the text is clean. **The
honest, representative result is the Colab run with real Whisper
transcription** (Section 5 of the notebook) — any drop from 100% there
is attributable to ASR mis-transcriptions (e.g. a misheard digit), which
is itself a useful, reportable finding.

## Scope & limitations

- English-language ATC phraseology only; advisory/monitoring only (no
  control of aircraft or communication with pilots); not a certified
  safety tool; covers the five field types listed above, not full ICAO
  phraseology; not deployed to a live operational tower.
- The rule-based extractor handles standard phraseology reliably (see
  `tests/`); the `_call_llm` hook in `extraction_agent/extract.py` is
  where you'd plug in an LLM for phrasing the rules don't catch.

## Tests

```bash
python -m pytest tests/ -v
```
16 unit tests cover every field type for the extraction agent and every
verdict/severity branch of the reasoning agent.

## Project layout

```
ReadbackGuard/
├── audio_ingest/     # pipeline orchestration
├── asr/              # speech-to-text
├── extraction_agent/ # transcript -> structured fields
├── reasoning_agent/  # field comparison -> verdict + explanation
├── dashboard/         # Streamlit review UI
├── eval/              # evaluation harness
├── data/               # dataset generator, raw audio, labels
├── notebooks/        # Colab notebook (+ its generator script)
├── tests/            # unit tests
└── requirements.txt
```
