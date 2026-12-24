"""
ReadbackGuard review dashboard.

Run with:  streamlit run dashboard/app.py
(from the repo root, so the data/ and *_agent packages resolve)

Shows every processed exchange, lets you filter to flagged (non-MATCH)
ones, play back the original instruction/readback audio, and see the
agent's structured fields and plain-language explanation side by side.
"""
import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

st.set_page_config(page_title="ReadbackGuard", layout="wide")
st.title("ReadbackGuard — ATC Readback Review Dashboard")

INCIDENTS_PATH = ROOT / "data" / "incidents.json"

if not INCIDENTS_PATH.exists():
    st.warning(
        "No processed incidents found yet. Run `python -m audio_ingest.pipeline` "
        "(optionally with `--use-asr` wired in) first."
    )
    st.stop()

incidents = json.loads(INCIDENTS_PATH.read_text())

col1, col2, col3 = st.columns(3)
col1.metric("Total exchanges", len(incidents))
flagged = [i for i in incidents if i["verdict"] != "MATCH"]
col2.metric("Flagged", len(flagged))
high_sev = [i for i in incidents if i["severity"] == "high"]
col3.metric("High severity", len(high_sev))

show_only_flagged = st.checkbox("Show only flagged exchanges", value=True)
severity_filter = st.multiselect("Severity", ["high", "medium", "low", "none"],
                                  default=["high", "medium", "low"])

rows = incidents
if show_only_flagged:
    rows = [r for r in rows if r["verdict"] != "MATCH"]
rows = [r for r in rows if r["severity"] in severity_filter]

st.caption(f"Showing {len(rows)} of {len(incidents)} exchanges")

VERDICT_COLOR = {
    "MATCH": "green",
    "MISMATCH": "red",
    "INCOMPLETE": "orange",
    "NO_READBACK": "red",
}

for r in rows:
    color = VERDICT_COLOR.get(r["verdict"], "gray")
    with st.expander(f":{color}[{r['verdict']}] — {r['id']} ({r['callsign']}) — severity: {r['severity']}"):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Controller instruction**")
            st.write(r["instruction_text"])
            st.json(r["instruction_fields"])
            audio_path = ROOT / r["instruction_audio"] if r.get("instruction_audio") else None
            if audio_path and audio_path.exists():
                st.audio(str(audio_path))
        with c2:
            st.markdown("**Pilot readback**")
            st.write(r["readback_text"])
            st.json(r["readback_fields"])
            audio_path = ROOT / r["readback_audio"] if r.get("readback_audio") else None
            if audio_path and audio_path.exists():
                st.audio(str(audio_path))

        st.markdown("**Agent reasoning**")
        st.info(r["explanation"])
        st.caption(f"Processing time: {r['processing_time_sec']}s")
