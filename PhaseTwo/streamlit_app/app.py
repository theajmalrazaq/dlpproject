import hashlib
import html
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from emotion_core import load_bundle, normalize_columns, predict, trend_table, validate

APP_DIR = Path(__file__).resolve().parent
MODEL_DIR = APP_DIR / "model"

BG = "#FFFFFF"
SURFACE = "#F8FAFC"
BORDER = "#E2E8F0"
TEXT = "#0F172A"
MUTED = "#64748B"
ACCENT = "#DC2626"
GRID = "#E2E8F0"

EMO_COLORS = {
    "neutral": "#64748B",
    "anger": "#DC2626",
    "happy": "#16A34A",
    "sad": "#2563EB",
    "fear": "#7C3AED",
    "surprise": "#D97706",
    "disgust": "#92400E",
    "contempt": "#DB2777",
    "sarcastic": "#0891B2",
    "excited": "#EA580C",
    "sympathetic": "#3B82F6",
    "hopeful": "#0D9488",
}


st.set_page_config(
    page_title="Podcast Emotion Explorer",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    }}

    .block-container {{
        padding-top: 3.5rem;
        padding-bottom: 3rem;
        max-width: 1200px;
    }}

    .hero-wrap {{
        text-align: center;
        width: 100%;
        margin: 0 auto 1.75rem auto;
    }}

    .hero-title {{
        font-size: 2.1rem;
        font-weight: 700;
        letter-spacing: -0.025em;
        color: {TEXT};
        margin: 0 0 0.45rem 0;
        line-height: 1.18;
        text-align: center !important;
    }}

    .hero-title a {{
        display: none !important;
    }}

    .hero-subtitle {{
        font-size: 1rem;
        color: {MUTED};
        margin: 0 auto !important;
        max-width: 680px;
        line-height: 1.55;
        text-align: center !important;
    }}

    .episode-bar {{
        display: flex;
        flex-wrap: wrap;
        gap: 1.5rem;
        align-items: center;
        font-size: 0.9rem;
        color: {MUTED};
    }}

    .episode-bar strong {{
        color: {TEXT};
        font-weight: 600;
    }}

    div[data-testid="stMetric"] {{
        padding: 0.15rem 0;
    }}

    div[data-testid="stMetricValue"] {{
        font-size: 1.65rem;
        font-weight: 700;
        letter-spacing: -0.02em;
    }}

    .stTabs [data-baseweb="tab-list"] {{
        gap: 0.5rem;
        border-bottom: 1px solid {BORDER};
        margin-bottom: 1rem;
    }}

    .stTabs [data-baseweb="tab"] {{
        padding: 0.6rem 1.1rem;
        font-weight: 500;
    }}

    #MainMenu {{visibility: hidden;}}
    footer {{visibility: hidden;}}
    </style>
    """,
    unsafe_allow_html=True,
)


def emotion_scale(order):
    return alt.Scale(domain=order, range=[EMO_COLORS.get(c, ACCENT) for c in order])


def styled(chart, height):
    axis = dict(
        labelColor=MUTED,
        titleColor=MUTED,
        gridColor=GRID,
        domainColor=BORDER,
        tickColor=BORDER,
        labelFontSize=11,
        titleFontSize=11,
        labelPadding=8,
        titlePadding=10,
        gridDash=[2, 4],
    )
    return (
        chart.properties(height=height)
        .configure(background="transparent")
        .configure_view(strokeWidth=0)
        .configure_axisX(**axis)
        .configure_axisY(**axis)
        .configure_legend(
            labelColor=MUTED,
            titleColor=MUTED,
            labelFontSize=11,
            titleFontSize=11,
            symbolSize=80,
            symbolStrokeWidth=0,
            labelLimit=160,
            padding=10,
            offset=12,
        )
    )


def band(cells):
    cols = st.columns(len(cells), gap="medium")
    for col, (label, value, note) in zip(cols, cells):
        with col, st.container(border=True):
            st.metric(label, value)
            if note:
                st.caption(note)


@st.cache_resource(show_spinner=False)
def get_bundle():
    return load_bundle(MODEL_DIR)


def confidence_label(score):
    if score >= 0.70:
        return "High confidence"
    if score >= 0.45:
        return "Moderate confidence"
    return "Low confidence"


def clock(seconds):
    seconds = int(round(float(seconds)))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


st.markdown(
    """
    <div class="hero-wrap">
        <h1 class="hero-title">Podcast Emotion Explorer</h1>
        <div class="hero-subtitle">
            Upload a transcribed podcast episode CSV to map emotion trends over time,
            or type an Urdu sentence to inspect its predicted emotion breakdown.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

try:
    with st.spinner("Getting the app ready…"):
        bundle = get_bundle()
except Exception as exc:
    st.error(
        f"**Couldn't load the emotion analyzer** — {type(exc).__name__}: {exc}\n\n"
        "Please check your internet connection and available memory, then try again."
    )
    if st.button("Try again"):
        st.cache_resource.clear()
        st.rerun()
    st.stop()

labels = bundle["cfg"]["labels"]

mode = st.segmented_control(
    "Mode",
    ["Upload Episode (CSV)", "Analyze Sentence"],
    default="Upload Episode (CSV)",
    label_visibility="collapsed",
)
if mode is None:
    mode = "Upload Episode (CSV)"

if mode == "Analyze Sentence":
    with st.container(border=True):
        sentence = st.text_area(
            "Urdu sentence or clip transcript",
            placeholder="یہاں اردو جملہ یا کلپ کا متن لکھیں…",
            height=120,
        )
        run_sentence = st.button("Analyze Sentence", type="primary")

    if run_sentence:
        if not sentence.strip():
            st.warning("Please enter an Urdu sentence to analyze.")
            st.stop()
        with st.spinner("Analyzing sentence…"):
            _, s_probs = predict(bundle, [sentence.strip()])
        st.session_state["sentence_result"] = {
            "text": sentence.strip(),
            "probs": s_probs[0],
        }

    s_res = st.session_state.get("sentence_result")
    if not s_res:
        st.info("Enter an Urdu sentence above and click **Analyze Sentence** to see its emotion breakdown.")
        st.stop()

    s_probs = s_res["probs"]
    ranked = sorted(zip(labels, s_probs), key=lambda kv: kv[1], reverse=True)
    top_emo, top_p = ranked[0]
    sec_emo, sec_p = ranked[1]

    band(
        [
            ("Predicted Emotion", top_emo.capitalize(), confidence_label(float(top_p))),
            ("Confidence", f"{top_p:.1%}", "Top emotion probability"),
            ("Runner-Up", sec_emo.capitalize(), f"{sec_p:.1%} probability"),
        ]
    )

    ranked_df = pd.DataFrame(ranked, columns=["emotion", "probability"])
    ranked_df["emotion_label"] = ranked_df["emotion"].str.capitalize()

    chart_col, stats_col = st.columns([1.8, 1], gap="medium")
    with chart_col:
        with st.container(border=True):
            st.subheader("Emotion Probability Breakdown")
            bars = (
                alt.Chart(ranked_df)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                .encode(
                    y=alt.Y("emotion:N", sort=None, title=None),
                    x=alt.X("probability:Q", title="Probability", axis=alt.Axis(format="%")),
                    color=alt.Color("emotion:N", scale=emotion_scale(labels), legend=None),
                    tooltip=[
                        alt.Tooltip("emotion_label:N", title="Emotion"),
                        alt.Tooltip("probability:Q", title="Confidence", format=".1%"),
                    ],
                )
            )
            st.altair_chart(styled(bars, 340), width="stretch")

    with stats_col:
        with st.container(border=True):
            st.subheader("All Scores")
            st.dataframe(
                ranked_df[["emotion_label", "probability"]],
                hide_index=True,
                width="stretch",
                height=340,
                column_config={
                    "emotion_label": st.column_config.TextColumn("Emotion"),
                    "probability": st.column_config.ProgressColumn(
                        "Probability",
                        format="percent",
                        min_value=0.0,
                        max_value=1.0,
                    ),
                },
            )
    st.stop()

with st.container(border=True):
    uploaded = st.file_uploader(
        "Episode transcript (CSV)",
        type=["csv"],
        help="Upload a UTF-8 CSV with start_s and transcript (or human_transcript) columns.",
    )

if uploaded is None:
    st.info("Upload an episode CSV above to get started.")
    st.stop()

uploaded_id = hashlib.md5(uploaded.getvalue()).hexdigest()

try:
    df = pd.read_csv(uploaded, encoding="utf-8-sig")
except Exception as exc:
    st.error(f"**We couldn't open this file as a CSV** — {type(exc).__name__}: {exc}")
    if st.button("Try another file"):
        st.rerun()
    st.stop()

df = normalize_columns(df)
errors = validate(df)
if errors:
    for message in errors:
        st.error(message)
    st.caption("Update your CSV columns and upload it again to continue.")
    st.stop()

df = df.copy()
df["start_s"] = pd.to_numeric(df["start_s"])
df["transcript"] = df["transcript"].fillna("").astype(str)
df = df.sort_values("start_s").reset_index(drop=True)

results = st.session_state.get("results")
has_results = bool(results and results.get("key") == uploaded_id)

with st.container(border=True):
    info_col, action_col = st.columns([2.4, 1], gap="medium")
    with info_col:
        st.markdown(
            f"""
            <div class="episode-bar">
                <span><strong>{html.escape(uploaded.name)}</strong></span>
                <span><strong>{len(df)}</strong> clips</span>
                <span><strong>{clock(df.start_s.max())}</strong> duration</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with action_col:
        button_label = "Re-analyze Episode" if has_results else "Analyze Episode"
        run = st.button(button_label, type="primary", width="stretch")

if run:
    t0 = time.time()
    with st.status("Analyzing episode…", expanded=True) as status:
        bar = st.progress(0.0)
        top_labels, probs = predict(
            bundle,
            df["transcript"].tolist(),
            progress=lambda f: bar.progress(min(1.0, f)),
        )
        elapsed = time.time() - t0
        bar.empty()
        status.update(label=f"Analyzed {len(df)} clips in {elapsed:.1f}s", state="complete")
    st.session_state["results"] = {
        "key": uploaded_id,
        "probs": probs,
        "elapsed": elapsed,
        "n": len(df),
    }
    has_results = True

if not has_results:
    st.info("Your episode is ready. Click **Analyze Episode** above to see the results.")
    st.stop()

results = st.session_state["results"]
probs = results["probs"]
pred = [labels[i] for i in probs.argmax(1)]
conf = probs.max(1)

out = pd.DataFrame(
    {
        "clip": range(1, len(df) + 1),
        "start_s": df["start_s"],
        "time": [clock(s) for s in df["start_s"]],
        "minute": (df["start_s"] / 60).round(2),
        "predicted_emotion": pred,
        "confidence": conf.round(3),
        "transcript": df["transcript"],
    }
)
for column in ["segment_id", "speaker"]:
    if column in df.columns:
        out.insert(1, column, df[column])

non_neutral = out[out.predicted_emotion != "neutral"]
dominant = non_neutral.predicted_emotion.mode().iat[0].capitalize() if len(non_neutral) else "—"
dominant_note = (
    f"{non_neutral.predicted_emotion.value_counts().iloc[0]} clips"
    if len(non_neutral)
    else "All clips neutral"
)

band(
    [
        ("Clips Analyzed", str(len(out)), f"{clock(df.start_s.max())} episode length"),
        ("Emotional Moments", f"{len(non_neutral) / len(out):.0%}", f"{len(non_neutral)} of {len(out)} clips"),
        ("Top Emotion", dominant, dominant_note),
        ("Avg. Confidence", f"{out.confidence.median():.0%}", "Typical prediction certainty"),
    ]
)

tab_trends, tab_table = st.tabs(["Emotion Trends & Timeline", "Clip Predictions & Export"])

with tab_trends:
    trend_hdr, trend_ctl = st.columns([2, 1], gap="medium")
    with trend_hdr:
        st.subheader("Emotion Trends")
        st.caption("Share of each emotion across 5-minute intervals")
    with trend_ctl:
        hide_neutral = st.toggle("Hide neutral clips", value=True)

    bin_min = 5
    order = [e for e in labels if not hide_neutral or e != "neutral"]
    trend = trend_table(out["minute"], out["predicted_emotion"], labels, bin_min)
    trend = trend[trend.emotion != "neutral"] if hide_neutral else trend

    trend_chart = (
        alt.Chart(trend)
        .mark_line(
            point=alt.OverlayMarkDef(size=55, filled=True, stroke=BG, strokeWidth=1.5),
            strokeWidth=2,
        )
        .encode(
            x=alt.X(
                "bin_start_min:Q",
                title="Episode time (minutes)",
                axis=alt.Axis(values=list(range(0, int(df.start_s.max() / 60) + bin_min, bin_min))),
            ),
            y=alt.Y("share:Q", title="Share of clips", axis=alt.Axis(format="%", tickCount=5)),
            color=alt.Color("emotion:N", scale=emotion_scale(order), title=None, sort=order),
            tooltip=[
                alt.Tooltip("bin:N", title="Interval (min)"),
                alt.Tooltip("emotion:N", title="Emotion"),
                alt.Tooltip("share:Q", title="Share", format=".1%"),
            ],
        )
        .interactive()
    )
    st.altair_chart(styled(trend_chart, 330), width="stretch")

    st.divider()

    st.subheader("Per-Clip Emotion Timeline")
    scatter = (
        alt.Chart(out)
        .mark_circle(size=85, stroke=BG, strokeWidth=1)
        .encode(
            x=alt.X("minute:Q", title="Episode time (minutes)"),
            y=alt.Y("predicted_emotion:N", title=None, sort=labels, axis=alt.Axis(labelOverlap="greedy")),
            color=alt.Color("predicted_emotion:N", scale=emotion_scale(labels), legend=None),
            opacity=alt.Opacity("confidence:Q", scale=alt.Scale(range=[0.35, 1.0]), legend=None),
            tooltip=[
                alt.Tooltip("clip:Q", title="Clip"),
                alt.Tooltip("time:N", title="Time"),
                alt.Tooltip("predicted_emotion:N", title="Emotion"),
                alt.Tooltip("confidence:Q", title="Confidence", format=".0%"),
                alt.Tooltip("transcript:N", title="Transcript"),
            ],
        )
        .interactive()
    )
    st.altair_chart(styled(scatter, 330), width="stretch")
    st.caption(
        "Each dot represents a clip — brighter dots indicate higher confidence. "
        "Hover over any dot to read its transcript."
    )

with tab_table:
    hdr_col, dl_col = st.columns([2.2, 1], gap="medium")
    with hdr_col:
        st.subheader("Predicted Emotions by Clip")
        st.caption(f"{len(out)} clips sorted by start time")
    with dl_col:
        st.download_button(
            "Download CSV",
            out.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{Path(uploaded.name).stem}_predictions.csv",
            mime="text/csv",
            type="primary",
            width="stretch",
        )

    columns = ["clip"] + (["speaker"] if "speaker" in out.columns else []) + [
        "time",
        "minute",
        "predicted_emotion",
        "confidence",
        "transcript",
    ]
    st.dataframe(
        out[columns],
        hide_index=True,
        width="stretch",
        height=min(520, 46 + 35 * len(out)),
        column_config={
            "clip": st.column_config.NumberColumn("Clip", width="small"),
            "speaker": st.column_config.TextColumn("Speaker", width="small"),
            "time": st.column_config.TextColumn("Time", width="small"),
            "minute": st.column_config.NumberColumn("Minute", format="%.2f", width="small"),
            "predicted_emotion": st.column_config.TextColumn("Emotion", width="small"),
            "confidence": st.column_config.ProgressColumn(
                "Confidence",
                format="percent",
                min_value=0.0,
                max_value=1.0,
                width="small",
            ),
            "transcript": st.column_config.TextColumn("Transcript", width="large"),
        },
    )
