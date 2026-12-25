"""
ReadbackGuard — Live Operations Dashboard

A control-room style monitoring UI, built to look and feel like an
industrial ATC safety monitoring console: dark theme, live KPI strip,
severity/verdict analytics, an auto-advancing "live feed" that replays
processed exchanges as if they were arriving in real time, and a replay
mode for finished recordings. Streamlit under the hood; everything else
is custom CSS + Plotly.

Run with:  streamlit run dashboard/app.py   (from the repo root)
"""
import json
import sys
import time
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

st.set_page_config(
    page_title="ReadbackGuard — Live Ops",
    page_icon="🛫",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ───────────────────────────── theme / CSS ─────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Rajdhani:wght@500;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap');

:root {
    --bg-0: #05070d;
    --bg-1: #0a0f1a;
    --bg-2: #111827;
    --panel: #0d1420;
    --border: #1e293b;
    --cyan: #22d3ee;
    --green: #34d399;
    --amber: #fbbf24;
    --red: #f87171;
    --text: #e2e8f0;
    --muted: #64748b;
}

html, body, [class*="css"] { font-family: 'Rajdhani', sans-serif; }
.stApp {
    background:
        radial-gradient(circle at 15% 0%, rgba(34,211,238,0.07), transparent 40%),
        radial-gradient(circle at 85% 100%, rgba(52,211,153,0.06), transparent 40%),
        var(--bg-0);
    color: var(--text);
}
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding-top: 1.2rem; max-width: 1500px; }

.rg-header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 14px 22px; margin-bottom: 18px; border-radius: 14px;
    background: linear-gradient(135deg, rgba(34,211,238,0.10), rgba(13,20,32,0.4));
    border: 1px solid var(--border);
}
.rg-title { font-size: 1.7rem; font-weight: 700; letter-spacing: 0.5px; color: #fff; margin: 0; }
.rg-sub { font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; color: var(--cyan); letter-spacing: 1.5px; text-transform: uppercase; }
.rg-live-dot { display:inline-block; width:9px; height:9px; border-radius:50%; background:var(--green);
    box-shadow: 0 0 8px var(--green); margin-right:7px; animation: pulse 1.4s infinite; }
@keyframes pulse { 0%{opacity:1;} 50%{opacity:0.35;} 100%{opacity:1;} }

.kpi-card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 16px 18px; position: relative; overflow: hidden;
}
.kpi-card::before { content:""; position:absolute; top:0; left:0; right:0; height:2px; background: var(--accent, var(--cyan)); }
.kpi-label { font-family:'JetBrains Mono', monospace; font-size:0.68rem; color: var(--muted); text-transform: uppercase; letter-spacing: 1.2px; }
.kpi-value { font-size: 2.1rem; font-weight: 700; color: #fff; line-height: 1.15; margin-top: 2px; }
.kpi-delta { font-size: 0.78rem; margin-top: 4px; font-family:'JetBrains Mono', monospace; }

.panel {
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 16px 18px;
}
.panel-title {
    font-size: 0.95rem; font-weight: 700; color: #fff; margin-bottom: 10px;
    display:flex; align-items:center; gap:8px;
}

.sev-badge { display:inline-block; padding: 2px 10px; border-radius: 999px; font-size: 0.72rem;
    font-weight: 700; font-family:'JetBrains Mono', monospace; letter-spacing: 0.5px; }
.sev-high { background: rgba(248,113,113,0.15); color: var(--red); border: 1px solid rgba(248,113,113,0.4); }
.sev-medium { background: rgba(251,191,36,0.15); color: var(--amber); border: 1px solid rgba(251,191,36,0.4); }
.sev-low { background: rgba(34,211,238,0.15); color: var(--cyan); border: 1px solid rgba(34,211,238,0.4); }
.sev-none { background: rgba(52,211,153,0.15); color: var(--green); border: 1px solid rgba(52,211,153,0.4); }

.feed-row { border-left: 3px solid var(--border); padding: 9px 14px; margin-bottom: 8px; border-radius: 0 10px 10px 0;
    background: rgba(255,255,255,0.015); font-family: 'JetBrains Mono', monospace; font-size: 0.82rem; }
.feed-row.high { border-left-color: var(--red); }
.feed-row.medium { border-left-color: var(--amber); }
.feed-row.low { border-left-color: var(--cyan); }
.feed-row.none { border-left-color: var(--green); }
.feed-meta { color: var(--muted); font-size: 0.72rem; }

.alert-banner {
    background: linear-gradient(90deg, rgba(248,113,113,0.18), rgba(248,113,113,0.02));
    border: 1px solid rgba(248,113,113,0.4); border-radius: 12px; padding: 12px 18px;
    margin-bottom: 16px; font-family: 'JetBrains Mono', monospace; color: #fecaca;
    animation: flash 2s ease-in-out infinite;
}
@keyframes flash { 0%,100%{ box-shadow: 0 0 0 rgba(248,113,113,0);} 50%{ box-shadow: 0 0 18px rgba(248,113,113,0.35);} }

div[data-testid="stExpander"] { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; }
.stCheckbox, .stMultiSelect, .stSlider { font-size: 0.85rem; }
hr { border-color: var(--border); }

/* sidebar -- base theme (.streamlit/config.toml) handles widget colors;
   this just tightens the sidebar's own background/border to match panels */
section[data-testid="stSidebar"] {
    background: var(--bg-1); border-right: 1px solid var(--border);
}
section[data-testid="stSidebar"] h3 { color: #fff !important; }
</style>
""", unsafe_allow_html=True)

INCIDENTS_PATH = ROOT / "data" / "incidents.json"

# ───────────────────────────── sidebar controls ─────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ Control Panel")
    live_mode = st.toggle("Live feed simulation", value=True,
                           help="Replays processed exchanges one by one, as if arriving in real time.")
    refresh_sec = st.slider("Feed interval (sec)", 1, 10, 3, disabled=not live_mode)
    st.divider()
    show_only_flagged = st.checkbox("Flagged only", value=False)
    severity_filter = st.multiselect("Severity", ["high", "medium", "low", "none"],
                                      default=["high", "medium", "low", "none"])
    st.divider()
    st.caption("ReadbackGuard v1.0 — monitoring prototype")
    st.caption("Not a certified safety tool.")

if not INCIDENTS_PATH.exists():
    st.warning(
        "No processed incidents found yet. Run `python -m audio_ingest.pipeline` first "
        "(optionally `--use-asr` on Colab for real Whisper transcription)."
    )
    st.stop()

all_incidents = json.loads(INCIDENTS_PATH.read_text())

if live_mode:
    st_autorefresh(interval=refresh_sec * 1000, key="rg_autorefresh")
    tick = st.session_state.get("rg_autorefresh", 0)
    n_visible = min(len(all_incidents), 3 + (tick or 0))
    incidents = all_incidents[:n_visible]
else:
    incidents = all_incidents

# ───────────────────────────── header ─────────────────────────────
status_html = (
    '<span class="rg-live-dot"></span>LIVE MONITORING' if live_mode else "⏸ REPLAY MODE (full dataset)"
)
st.markdown(f"""
<div class="rg-header">
    <div>
        <p class="rg-title">🛫 ReadbackGuard</p>
        <p class="rg-sub">ATC Readback Integrity Monitor</p>
    </div>
    <div class="rg-sub">{status_html}</div>
</div>
""", unsafe_allow_html=True)

# ───────────────────────────── KPI strip ─────────────────────────────
total = len(incidents)
flagged = [i for i in incidents if i["verdict"] != "MATCH"]
high_sev = [i for i in incidents if i["severity"] == "high"]
avg_latency = (sum(i["processing_time_sec"] for i in incidents) / total * 1000) if total else 0
detection_pct = (len(flagged) / total * 100) if total else 0

kpis = [
    ("EXCHANGES MONITORED", f"{total}", "cyan", None),
    ("FLAGGED EVENTS", f"{len(flagged)}", "amber", f"{detection_pct:.0f}% of traffic"),
    ("HIGH-SEVERITY ALERTS", f"{len(high_sev)}", "red", "altitude / heading / runway"),
    ("AVG. LATENCY", f"{avg_latency:.2f} ms", "green", "per exchange"),
]
cols = st.columns(4)
colors = {"cyan": "#22d3ee", "amber": "#fbbf24", "red": "#f87171", "green": "#34d399"}
for col, (label, value, accent, delta) in zip(cols, kpis):
    with col:
        st.markdown(f"""
        <div class="kpi-card" style="--accent: {colors[accent]}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {f'<div class="kpi-delta" style="color:{colors[accent]}">{delta}</div>' if delta else ''}
        </div>
        """, unsafe_allow_html=True)

# latest high-severity banner
recent_high = [i for i in incidents if i["severity"] == "high"]
if recent_high:
    latest = recent_high[-1]
    st.markdown(f"""
    <div class="alert-banner">
        🚨 ACTIVE ALERT — {latest['id']} ({latest['callsign']}) — {latest['verdict']} — {latest['explanation']}
    </div>
    """, unsafe_allow_html=True)

st.write("")

# ───────────────────────────── main grid ─────────────────────────────
left, right = st.columns([1.35, 1])

with left:
    st.markdown('<div class="panel"><div class="panel-title">📡 Live Exchange Feed</div>', unsafe_allow_html=True)

    rows = incidents
    if show_only_flagged:
        rows = [r for r in rows if r["verdict"] != "MATCH"]
    rows = [r for r in rows if r["severity"] in severity_filter]
    rows = list(reversed(rows))[:25]

    VERDICT_ICON = {"MATCH": "✅", "MISMATCH": "⚠️", "INCOMPLETE": "🟡", "NO_READBACK": "🚫"}

    if not rows:
        st.caption("No exchanges match the current filters yet.")
    for r in rows:
        sev = r["severity"]
        icon = VERDICT_ICON.get(r["verdict"], "•")
        st.markdown(f"""
        <div class="feed-row {sev}">
            {icon} <b>{r['verdict']}</b> &nbsp;|&nbsp; {r['id']} &nbsp;|&nbsp; {r['callsign']}
            <span class="sev-badge sev-{sev}" style="float:right">{sev.upper()}</span>
            <div class="feed-meta">{r['explanation'][:110]}{'…' if len(r['explanation'])>110 else ''}</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

with right:
    st.markdown('<div class="panel"><div class="panel-title">📊 Verdict Breakdown</div>', unsafe_allow_html=True)
    verdict_counts = {}
    for i in incidents:
        verdict_counts[i["verdict"]] = verdict_counts.get(i["verdict"], 0) + 1
    v_colors = {"MATCH": "#34d399", "MISMATCH": "#f87171", "INCOMPLETE": "#fbbf24", "NO_READBACK": "#dc2626"}
    fig = go.Figure(data=[go.Pie(
        labels=list(verdict_counts.keys()), values=list(verdict_counts.values()),
        hole=0.62, marker=dict(colors=[v_colors.get(k, "#64748b") for k in verdict_counts.keys()],
                                line=dict(color="#05070d", width=2)),
        textfont=dict(color="#e2e8f0", family="JetBrains Mono"),
    )])
    fig.update_layout(
        showlegend=True, legend=dict(font=dict(color="#94a3b8", size=11), orientation="h", y=-0.1),
        margin=dict(t=10, b=10, l=10, r=10), height=260,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        annotations=[dict(text=f"{total}", x=0.5, y=0.52, font=dict(size=26, color="#fff"), showarrow=False),
                     dict(text="TOTAL", x=0.5, y=0.40, font=dict(size=10, color="#64748b"), showarrow=False)],
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.markdown('</div>', unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="panel"><div class="panel-title">⏱ Latency Trend</div>', unsafe_allow_html=True)
    times = [i["processing_time_sec"] * 1000 for i in incidents]
    fig2 = go.Figure(data=[go.Scatter(
        y=times, mode="lines", line=dict(color="#22d3ee", width=2),
        fill="tozeroy", fillcolor="rgba(34,211,238,0.12)",
    )])
    fig2.update_layout(
        margin=dict(t=10, b=10, l=10, r=10), height=180,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, color="#64748b", title=None),
        yaxis=dict(showgrid=True, gridcolor="#1e293b", color="#64748b", title="ms"),
    )
    st.plotly_chart(fig2, use_container_width=True, config={"displayModeBar": False})
    st.markdown('</div>', unsafe_allow_html=True)

st.write("")

# ───────────────────────────── detail inspector ─────────────────────────────
st.markdown('<div class="panel"><div class="panel-title">🔍 Exchange Inspector</div>', unsafe_allow_html=True)
options = [f"{r['id']} — {r['callsign']} — {r['verdict']}" for r in incidents]
if options:
    choice = st.selectbox("Select an exchange to inspect", options, index=len(options) - 1, label_visibility="collapsed")
    r = incidents[options.index(choice)]

    c1, c2, c3 = st.columns([1, 1, 0.8])
    with c1:
        st.markdown("**📻 Controller instruction**")
        st.code(r["instruction_text"], language=None)
        st.json(r["instruction_fields"])
        audio_path = ROOT / r["instruction_audio"] if r.get("instruction_audio") else None
        if audio_path and audio_path.exists():
            st.audio(str(audio_path))
    with c2:
        st.markdown("**🎙 Pilot readback**")
        st.code(r["readback_text"], language=None)
        st.json(r["readback_fields"])
        audio_path = ROOT / r["readback_audio"] if r.get("readback_audio") else None
        if audio_path and audio_path.exists():
            st.audio(str(audio_path))
    with c3:
        st.markdown("**🧠 Agent verdict**")
        sev = r["severity"]
        st.markdown(f'<span class="sev-badge sev-{sev}">{r["verdict"]} · {sev.upper()}</span>', unsafe_allow_html=True)
        st.write("")
        st.info(r["explanation"])
        st.caption(f"Processing time: {r['processing_time_sec']*1000:.2f} ms")
else:
    st.caption("No exchanges to inspect yet.")
st.markdown('</div>', unsafe_allow_html=True)
