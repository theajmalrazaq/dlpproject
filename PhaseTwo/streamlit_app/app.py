import hashlib
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from emotion_core import load_bundle, normalize_columns, predict, trend_table, validate

APP_DIR = Path(__file__).resolve().parent

BG = "#0E1116"
SURFACE = "#141A21"
BORDER = "#232C36"
TEXT = "#E6EDF3"
MUTED = "#8B98A5"
ACCENT = "#5EEAD4"
GRID = "#1B242D"

EMO_COLORS = {
    "neutral": "#7D8B99",
    "anger": "#F26D6D",
    "happy": "#4ADE80",
    "sad": "#60A5FA",
    "fear": "#A78BFA",
    "surprise": "#FDE047",
    "disgust": "#BFA069",
    "contempt": "#F472B6",
    "sarcastic": "#22D3EE",
    "excited": "#FB923C",
    "sympathetic": "#93C5FD",
    "hopeful": "#86EFAC",
}


def _first_dir(*candidates):
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return candidates[0]


MODEL_DIR = _first_dir(
    APP_DIR / "model",
    APP_DIR.parent / "model",
    Path.cwd() / "model",
    Path.cwd() / "phase2" / "deliverables" / "streamlit_app" / "model",
    Path.cwd() / "PhaseTwo" / "streamlit_app" / "model",
)
FIG_DIR = _first_dir(
    APP_DIR.parent / "report" / "figures",
    Path.cwd() / "phase2" / "deliverables" / "report" / "figures",
    Path.cwd() / "PhaseTwo" / "report" / "figures",
)

st.set_page_config(
    page_title="Emotion Instrument · Urdu podcasts",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="collapsed",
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
        labelFontSize=10,
        titleFontSize=10,
        labelPadding=6,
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
            labelFontSize=10,
            titleFontSize=10,
            symbolSize=70,
            symbolStrokeWidth=0,
            labelLimit=160,
            padding=10,
            offset=12,
        )
    )


def section(number, title, hint=""):
    st.caption(f"{number} · {hint.upper()}" if hint else number)
    st.subheader(title)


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


def clock(seconds):
    seconds = int(round(float(seconds)))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


st.caption("DLP · PHASE 2 · URDU PODCAST EMOTION · 12 LABELS")
st.title("Read the model, not the wrapper.")
st.markdown(
    "Upload a transcribed episode and every clip is scored against 12 emotions. "
    "The trend, the per-clip confidence and the held-out figures that justify them "
    "sit on one screen instead of separate tabs."
)
st.caption("e5-base · mean-pooled · MLP 512→256 · held-out macro-F1 0.206 on 12 classes")

try:
    with st.spinner("Loading the encoder and emotion head (first run only)…"):
        bundle = get_bundle()
except Exception as exc:
    st.error(
        f"**The model could not be loaded** — {type(exc).__name__}: {exc}\n\n"
        "The first start downloads intfloat/multilingual-e5-base (~1.1 GB) from the "
        "Hugging Face Hub, so it needs network access and roughly 1 GB of RAM."
    )
    if st.button("Retry model load"):
        st.cache_resource.clear()
        st.rerun()
    st.stop()

cfg = bundle["cfg"]
sel = cfg["selected"]
labels = cfg["labels"]
head_name = f"MLP {cfg['arch']['hidden'][0]}→{cfg['arch']['hidden'][1]}"

band(
    [
        ("Encoder", cfg["encoder"].split("/")[-1], f"{cfg['pooling']}-pooled · {cfg['max_len']} tokens"),
        ("Head", head_name, f"GELU · dropout {cfg['arch']['dropout']} · seed {sel['seed']}"),
        ("Held-out macro-F1", f"{sel['test_macro_f1']:.3f}", f"validation {sel['val_macro_f1']:.3f}"),
        ("Labels", str(len(labels)), "neutral + 11 emotions"),
    ]
)

section("01", "Episode input", "dataset intake · one row per clip")

up_col, guide_col = st.columns([1.3, 1], gap="medium")
with up_col:
    with st.container(border=True):
        uploaded = st.file_uploader(
            "Episode CSV",
            type=["csv"],
            help="UTF-8 CSV. Needs a start_s column (seconds) and a transcript column; "
            "human_transcript is accepted as an alias.",
        )
with guide_col:
    with st.container(border=True):
        if uploaded is None:
            st.markdown("**No episode loaded**")
            st.markdown(
                "The app scores every clip of one episode at a time. Drop the CSV exported "
                "from the transcription pipeline — no sampling, no editing."
            )
            st.markdown(
                "1. time in seconds for the start of each clip\n"
                "2. the Urdu transcript for that clip\n"
                "3. one row per clip; speaker and segment_id are used when present"
            )
            st.caption("Required: start_s · transcript — optional: human_transcript, speaker")
        else:
            st.markdown("**How the readout works**")
            st.markdown(
                "Each transcript is embedded with the e5 encoder, standardised with the "
                "training scaler and passed through the 512→256 MLP. The softmax over 12 "
                "labels is the confidence shown per clip."
            )
            st.caption("Weights and code ship with the repository · no episode data is stored")

if uploaded is None:
    st.caption("Awaiting an episode · nothing is scored until you run it")
    st.stop()

uploaded_id = hashlib.md5(uploaded.getvalue()).hexdigest()
try:
    df = pd.read_csv(uploaded, encoding="utf-8-sig")
except Exception as exc:
    st.error(f"**Could not read the file as CSV** — {type(exc).__name__}: {exc}")
    if st.button("Choose another file"):
        st.rerun()
    st.stop()

df = normalize_columns(df)
errors = validate(df)
if errors:
    for message in errors:
        st.error(message)
    st.caption("Fix the header row and upload again — the previous file is replaced, not merged.")
    st.stop()

df = df.copy()
df["start_s"] = pd.to_numeric(df["start_s"])
df["transcript"] = df["transcript"].fillna("").astype(str)
df = df.sort_values("start_s").reset_index(drop=True)

band(
    [
        ("Clips", str(len(df)), uploaded.name[:34]),
        ("Episode length", f"{df.start_s.max() / 60:.1f} min", "from the last clip start"),
        (
            "Speakers",
            str(df["speaker"].nunique()) if "speaker" in df.columns else "—",
            "from the speaker column" if "speaker" in df.columns else "no speaker column",
        ),
        ("Transcript", f"{df['transcript'].str.len().sum() / 1000:.1f}k chars", "input to the encoder"),
    ]
)

run_col, hint_col = st.columns([1, 2.2], gap="medium")
with run_col:
    run = st.button("Run classification", type="primary", width="stretch")
with hint_col:
    st.caption(
        f"Runs on CPU, {len(df)} clips. The encoder is embedded once per browser session, "
        "so a second run is faster than the first; progress is shown below."
    )

if run:
    t0 = time.time()
    with st.status("Scoring clips", expanded=True) as status:
        bar = st.progress(0.0)
        top_labels, probs = predict(
            bundle,
            df["transcript"].tolist(),
            progress=lambda f: bar.progress(min(1.0, f)),
        )
        elapsed = time.time() - t0
        bar.empty()
        status.update(label=f"Scored {len(df)} clips in {elapsed:.1f} s", state="complete")
    st.session_state["results"] = {
        "key": uploaded_id,
        "probs": probs,
        "elapsed": elapsed,
        "n": len(df),
    }

results = st.session_state.get("results")
if not results or results.get("key") != uploaded_id:
    st.info(
        "**Awaiting a run.** The episode is parsed and valid. Run the classifier to score "
        "every clip; the timeline, the readout and the table fill in afterwards."
    )
    st.stop()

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
dominant = non_neutral.predicted_emotion.mode().iat[0] if len(non_neutral) else "—"

band(
    [
        ("Clips scored", str(len(out)), f"in {results['elapsed']:.1f} s on CPU"),
        ("Non-neutral clips", f"{len(non_neutral) / len(out):.0%}", f"{len(non_neutral)} of {len(out)}"),
        (
            "Most frequent emotion",
            dominant,
            f"{non_neutral.predicted_emotion.value_counts().iloc[0]} clips"
            if len(non_neutral)
            else "all clips neutral",
        ),
        ("Median confidence", f"{out.confidence.median():.3f}", "softmax of the top label"),
    ]
)

section("02", "Clip readout", "confidence over all 12 labels")

pick_col, note_col = st.columns([1, 1.5], gap="medium")
with pick_col:
    idx = st.selectbox(
        "Clip",
        options=list(range(len(out))),
        format_func=lambda i: (
            f"{out['clip'][i]:03d} · {out.time[i]} · {out.predicted_emotion[i]} · {out.confidence[i]:.2f}"
            + (f" · {out.speaker[i]}" if "speaker" in out.columns else "")
        ),
    )
row = out.iloc[idx]
speaker = f" · {row.speaker}" if "speaker" in out.columns and pd.notna(row.speaker) else ""
with note_col:
    st.caption(
        f"Clip {row['clip']:03d} starts at {row.time} (minute {row.minute:.2f}){speaker}. "
        "Sorted by start time; the strongest label leads the readout."
    )

readout_col, evidence_col = st.columns([2.1, 1], gap="medium")

with readout_col:
    ranked = sorted(zip(labels, probs[idx]), key=lambda kv: kv[1], reverse=True)
    ranked_df = pd.DataFrame(ranked, columns=["emotion", "probability"])
    bars = (
        alt.Chart(ranked_df)
        .mark_bar(cornerRadiusTopRight=2, cornerRadiusBottomRight=2)
        .encode(
            y=alt.Y("emotion:N", sort=None, title=None),
            x=alt.X("probability:Q", title="softmax probability", axis=alt.Axis(format="%")),
            color=alt.Color("emotion:N", scale=emotion_scale(labels), legend=None),
            tooltip=[
                alt.Tooltip("emotion:N", title="emotion"),
                alt.Tooltip("probability:Q", title="P", format=".3f"),
            ],
        )
    )
    st.altair_chart(styled(bars, 300), width="stretch")
    st.caption(
        f"Ranked strongest first — {ranked_df.emotion.iat[0]} at P = {ranked_df.probability.iat[0]:.3f}. "
        "Values are softmax probabilities, not calibrated frequencies."
    )
    with st.container(border=True):
        st.caption("TRANSCRIPT · URDU")
        st.markdown(f"> {row.transcript}" if row.transcript else "> _(empty transcript)_")

with evidence_col:
    st.metric("Predicted emotion", row.predicted_emotion)
    st.metric("Confidence", f"{row.confidence:.3f}", help="Softmax of the top label, not calibrated.")
    confusion = FIG_DIR / "cm_emotion.png"
    st.caption("EVIDENCE · WHAT THE MODEL CONFUSES")
    if confusion.exists():
        st.image(str(confusion), width="stretch")
        st.caption("Held-out test confusion, row-normalised: 12 classes (left), 7 classes (right).")
    else:
        st.info("The confusion-matrix figure is not in this checkout.")

section("03", "Timeline", "emotion share per bin · per-clip scatter")

ctl_a, ctl_b, ctl_c = st.columns([1.2, 1, 1.4], gap="medium")
with ctl_a:
    bin_min = st.slider("Trend bin (minutes)", 1, 15, 5)
with ctl_b:
    hide_neutral = st.checkbox("Hide neutral", value=True)
with ctl_c:
    st.caption(
        f"Episode runs {df.start_s.min() / 60:.0f}–{df.start_s.max() / 60:.0f} min · "
        f"{(df.start_s.max() // 60 // bin_min) + 1} bins"
    )

order = [e for e in labels if not hide_neutral or e != "neutral"]
trend = trend_table(out["minute"], out["predicted_emotion"], labels, bin_min)
trend = trend[trend.emotion != "neutral"] if hide_neutral else trend

trend_chart = (
    alt.Chart(trend)
    .mark_line(point=alt.OverlayMarkDef(size=45, filled=True, stroke=BG, strokeWidth=1.5), strokeWidth=1.6)
    .encode(
        x=alt.X(
            "bin_start_min:Q",
            title="minute at start of bin",
            axis=alt.Axis(values=list(range(0, int(df.start_s.max() / 60) + bin_min, bin_min))),
        ),
        y=alt.Y("share:Q", title="share of clips", axis=alt.Axis(format="%", tickCount=5)),
        color=alt.Color("emotion:N", scale=emotion_scale(order), title=None, sort=order),
        tooltip=[
            alt.Tooltip("bin:N", title="bin (min)"),
            alt.Tooltip("emotion:N", title="emotion"),
            alt.Tooltip("share:Q", title="share", format=".1%"),
        ],
    )
    .interactive()
)
st.altair_chart(styled(trend_chart, 330), width="stretch")

scatter = (
    alt.Chart(out)
    .mark_circle(size=80, stroke=BG, strokeWidth=1)
    .encode(
        x=alt.X("minute:Q", title="minute"),
        y=alt.Y("predicted_emotion:N", title=None, sort=labels, axis=alt.Axis(labelOverlap="greedy")),
        color=alt.Color("predicted_emotion:N", scale=emotion_scale(labels), legend=None),
        opacity=alt.Opacity("confidence:Q", scale=alt.Scale(range=[0.35, 1.0]), legend=None),
        tooltip=[
            alt.Tooltip("clip:Q", title="clip"),
            alt.Tooltip("time:N", title="start"),
            alt.Tooltip("predicted_emotion:N", title="emotion"),
            alt.Tooltip("confidence:Q", title="P", format=".3f"),
            alt.Tooltip("transcript:N", title="transcript"),
        ],
    )
    .interactive()
)
st.altair_chart(styled(scatter, 340), width="stretch")
st.caption(
    "One dot per clip; opacity follows the confidence, so faint dots are the clips the model "
    "is least sure about. Hover for the transcript."
)

section("04", "Predictions", f"{len(out)} rows · sorted by start time")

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
    height=min(440, 44 + 35 * len(out)),
    column_config={
        "clip": st.column_config.NumberColumn("clip", width="small"),
        "speaker": st.column_config.TextColumn("speaker", width="small"),
        "time": st.column_config.TextColumn("start", width="small"),
        "minute": st.column_config.NumberColumn("minute", format="%.2f", width="small"),
        "predicted_emotion": st.column_config.TextColumn("emotion", width="small"),
        "confidence": st.column_config.NumberColumn("P", format="%.3f", width="small"),
        "transcript": st.column_config.TextColumn("transcript", width="large"),
    },
)

download_col, _ = st.columns([1, 2.2], gap="medium")
with download_col:
    st.download_button(
        "Download predictions (CSV)",
        out.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"{Path(uploaded.name).stem}_predictions.csv",
        mime="text/csv",
        width="stretch",
    )

section("05", "Evidence", "held-out evaluation, from the phase 2 report")

figures = [
    ("qwen_vs_human.png", "How Qwen labels each human emotion (row-normalised). Almost every emotion collapses to neutral."),
    ("label_budget.png", "Test macro-F1 (7 classes) against the share of training episodes with human labels."),
    ("trend_nonneutral.png", "Share of non-neutral clips per 5-minute bin and genre, from Qwen labels (orange) and human labels (blue), with 95% CIs."),
    ("ae_maps.png", "2-D autoencoder codes of all clips, coloured by human emotion (top) and genre (bottom), for the four embeddings."),
    ("cm_genre.png", "Episode-level confusion for the genre classifier, the strongest task in the report."),
]
available = [(path, caption) for path, caption in figures if (FIG_DIR / path).exists()]
if available:
    for start in range(0, len(available), 2):
        chunk = available[start : start + 2]
        for col, (path, caption) in zip(st.columns(len(chunk), gap="medium"), chunk):
            with col, st.container(border=True):
                st.image(str(FIG_DIR / path), width="stretch")
                st.caption(caption)
    st.caption(
        "Figures are rendered from the phase 2 report. The app does not retrain or "
        "recalibrate; it applies the shipped weights."
    )
else:
    st.info("No report figures were found next to this app. The readout still works; the evidence panel stays empty.")

st.divider()
st.caption(
    f"Confidences are relative, not calibrated — held-out macro-F1 is {sel['test_macro_f1']:.3f} on "
    f"12 classes, so read them as a ranking, not a probability of being right.  "
    f"{cfg['encoder']} · MLP {cfg['arch']['hidden'][0]}→{cfg['arch']['hidden'][1]} · {len(labels)} labels"
)
