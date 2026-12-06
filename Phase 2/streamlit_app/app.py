import hashlib
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import ui
from emotion_core import load_bundle, normalize_columns, predict, trend_table, validate

APP_DIR = Path(__file__).resolve().parent


def _first_dir(*candidates):
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return candidates[0]


# Look for the model and the figures next to this file first, then under the
# repository root Streamlit Cloud runs from, whichever name the folder has.
MODEL_DIR = _first_dir(
    APP_DIR / "model",
    APP_DIR.parent / "model",
    Path.cwd() / "model",
    Path.cwd() / "phase2" / "deliverables" / "streamlit_app" / "model",
    Path.cwd() / "Phase 2" / "streamlit_app" / "model",
)
FIG_DIR = _first_dir(
    APP_DIR.parent / "report" / "figures",
    Path.cwd() / "phase2" / "deliverables" / "report" / "figures",
    Path.cwd() / "Phase 2" / "report" / "figures",
)

st.set_page_config(
    page_title="Emotion Instrument · Urdu podcasts",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)
ui.inject(st)

ORDER = list(ui.EMO_COLORS)
COLOR_SCALE = alt.Scale(domain=ORDER, range=[ui.EMO_COLORS[c] for c in ORDER])


@st.cache_resource(show_spinner=False)
def get_bundle():
    return load_bundle(MODEL_DIR)


def clock(seconds):
    seconds = int(round(float(seconds)))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


st.markdown(
    ui.hero(
        "DLP · PHASE 2 · URDU PODCAST EMOTION · 12 LABELS",
        "Read the model, not the wrapper.",
        "Upload a transcribed episode and every clip is scored against 12 emotions. "
        "The trend, the per-clip confidence and the held-out figures that justify them "
        "sit on one screen instead of separate tabs.",
        ["Encoder e5-base · 768-d", "Head MLP 512/256", "Held-out macro-F1 0.206"],
    ),
    unsafe_allow_html=True,
)

try:
    with st.spinner("Loading the encoder and emotion head (first run only)…"):
        bundle = get_bundle()
except Exception as exc:  # network, missing weights, out of memory
    st.markdown(
        ui.error_panel(
            "The model could not be loaded",
            f"{type(exc).__name__}: {exc}",
            "The first start downloads intfloat/multilingual-e5-base (~1.1 GB) from the "
            "Hugging Face Hub, so it needs network access and roughly 1 GB of RAM.",
        ),
        unsafe_allow_html=True,
    )
    if st.button("Retry model load"):
        st.cache_resource.clear()
        st.rerun()
    st.stop()

cfg = bundle["cfg"]
sel = cfg["selected"]
labels = cfg["labels"]
hidden = cfg["arch"]["hidden"]
head_name = f"MLP {hidden[0]}→{hidden[1]}"

st.markdown(
    ui.band([
        ("Encoder", cfg["encoder"].split("/")[-1], f"{cfg['pooling']}-pooled · {cfg['max_len']} tokens"),
        ("Head", head_name, f"GELU · dropout {cfg['arch']['dropout']} · seed {sel['seed']}"),
        ("Held-out macro-F1", f"{sel['test_macro_f1']:.3f}", f"validation {sel['val_macro_f1']:.3f}"),
        ("Labels", str(len(labels)), "neutral + 11 emotions"),
    ]),
    unsafe_allow_html=True,
)

# ── 01 episode input ─────────────────────────────────────────────────────────
st.markdown(ui.section("01", "Episode input", "CSV · one row per clip"), unsafe_allow_html=True)

left, right = st.columns([1.25, 1], gap="medium")
with left:
    uploaded = st.file_uploader(
        "Episode CSV",
        type=["csv"],
        label_visibility="collapsed",
        help="UTF-8 CSV. Needs a start_s column (seconds) and a transcript column; "
             "human_transcript is accepted as an alias.",
    )
with right:
    if uploaded is None:
        st.markdown(
            ui.empty_state(
                "No episode loaded",
                "The app scores every clip of one episode at a time. Drop the CSV "
                "exported from the transcription pipeline — no sampling, no editing.",
                [
                    "time in seconds for the start of each clip (start_s)",
                    "the Urdu transcript for that clip (transcript, or human_transcript)",
                    "one row per clip; speaker and segment_id are used when present",
                ],
                ["start_s", "transcript"],
                ["human_transcript", "speaker"],
            ),
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            ui.panel("How the readout works", "Each transcript is embedded with the "
                     "e5 encoder, standardised with the training scaler and passed "
                     "through the 512→256 MLP. The softmax over 12 labels is the "
                     "confidence shown per clip."),
            unsafe_allow_html=True,
        )

if uploaded is None:
    st.markdown(
        ui.footer(
            "Weights and code ship with the repository · no episode data is stored",
            f"{cfg['encoder']} · {len(labels)} labels",
        ),
        unsafe_allow_html=True,
    )
    st.stop()

uploaded_id = hashlib.md5(uploaded.getvalue()).hexdigest()
try:
    df = pd.read_csv(uploaded, encoding="utf-8-sig")
except Exception as exc:
    st.markdown(ui.error_panel("Could not read the file as CSV", f"{type(exc).__name__}: {exc}"), unsafe_allow_html=True)
    st.stop()

df = normalize_columns(df)
errors = validate(df)
if errors:
    for msg in errors:
        st.error(msg)
    st.stop()

df = df.copy()
df["start_s"] = pd.to_numeric(df["start_s"])
df["transcript"] = df["transcript"].fillna("").astype(str)
df = df.sort_values("start_s").reset_index(drop=True)

file_cells = [
    ("Clips", str(len(df)), uploaded.name[:34], True),
    ("Episode length", f"{df.start_s.max() / 60:.1f} min", "from the last clip start"),
    ("Speakers", str(df["speaker"].nunique()) if "speaker" in df.columns else "—",
     "from the speaker column" if "speaker" in df.columns else "no speaker column"),
    ("Transcript", f"{df['transcript'].str.len().sum() / 1000:.1f}k chars", "input to the encoder"),
]
st.markdown(ui.band(file_cells), unsafe_allow_html=True)

run_col, hint_col = st.columns([1, 2.2], gap="medium")
with run_col:
    run = st.button("Run classification", type="primary")
with hint_col:
    st.markdown(
        f'<p class="mi-note">Runs on CPU, {len(df)} clips. The encoder is embedded once per '
        'browser session, so a second run is faster than the first; progress is shown below.</p>',
        unsafe_allow_html=True,
    )

if run:
    bar = st.progress(0.0, text="Embedding and scoring clips…")
    t0 = time.time()
    top_labels, probs = predict(
        bundle, df["transcript"].tolist(),
        progress=lambda f: bar.progress(f, text=f"Embedding and scoring clips… {f:.0%}"),
    )
    elapsed = time.time() - t0
    bar.empty()
    st.session_state["results"] = {
        "key": uploaded_id, "probs": probs, "elapsed": elapsed, "n": len(df),
    }

results = st.session_state.get("results")
if not results or results.get("key") != uploaded_id:
    st.markdown(
        ui.panel("Awaiting a run", "The episode is parsed and valid. Run the classifier "
                 "to score every clip, then the timeline, the readout and the table fill in."),
        unsafe_allow_html=True,
    )
    st.stop()

probs = results["probs"]
pred = [labels[i] for i in probs.argmax(1)]
conf = probs.max(1)

out = pd.DataFrame({
    "clip": range(1, len(df) + 1),
    "start_s": df["start_s"],
    "time": [clock(s) for s in df["start_s"]],
    "minute": (df["start_s"] / 60).round(2),
    "predicted_emotion": pred,
    "confidence": conf.round(3),
    "transcript": df["transcript"],
})
for col in ["segment_id", "speaker"]:
    if col in df.columns:
        out.insert(1, col, df[col])

non_neutral = out[out.predicted_emotion != "neutral"]
dominant = non_neutral.predicted_emotion.mode().iat[0] if len(non_neutral) else "—"

st.markdown(
    ui.band([
        ("Clips scored", str(len(out)), f"in {results['elapsed']:.1f} s on CPU", True),
        ("Non-neutral clips", f"{len(non_neutral) / len(out):.0%}", f"{len(non_neutral)} of {len(out)}"),
        ("Most frequent emotion", dominant, f"{non_neutral.predicted_emotion.value_counts().iloc[0]} clips"
         if len(non_neutral) else "all clips neutral"),
        ("Median confidence", f"{out.confidence.median():.3f}", "softmax of the top label"),
    ]),
    unsafe_allow_html=True,
)

# ── 02 clip readout ──────────────────────────────────────────────────────────
st.markdown(ui.section("02", "Clip readout", "confidence over all 12 labels"), unsafe_allow_html=True)

sel_col, meta_col = st.columns([1, 1.5], gap="medium")
with sel_col:
    options = list(range(len(out)))
    idx = st.selectbox(
        "Clip",
        options=options,
        format_func=lambda i: (
            f"{out['clip'][i]:03d} · {out.time[i]} · {out.predicted_emotion[i]} · {out.confidence[i]:.2f}"
            + (f" · {out.speaker[i]}" if "speaker" in out.columns else "")
        ),
    )
with meta_col:
    row = out.iloc[idx]
    speaker = f" · {row.speaker}" if "speaker" in out.columns and pd.notna(row.speaker) else ""
    st.markdown(
        f'<p class="mi-note">Clip {row["clip"]:03d} starts at {row.time} (minute {row.minute:.2f})'
        f'{speaker}. Sorted by start time; the strongest label is highlighted in the accent.</p>',
        unsafe_allow_html=True,
    )

ranked = sorted(zip(labels, probs[idx]), key=lambda kv: kv[1], reverse=True)
st.markdown(
    ui.readout(
        f"Clip {out['clip'][idx]:03d} · {out.predicted_emotion[idx]}",
        f"{out.time[idx]} · P = {out.confidence[idx]:.3f}",
        ranked,
        out.transcript[idx],
    ),
    unsafe_allow_html=True,
)

# ── 03 timeline ──────────────────────────────────────────────────────────────
st.markdown(ui.section("03", "Timeline", "emotion share per bin · per-clip scatter"), unsafe_allow_html=True)

ctl_a, ctl_b, ctl_c = st.columns([1.2, 1, 1.4], gap="medium")
with ctl_a:
    bin_min = st.slider("Trend bin (minutes)", 1, 15, 5)
with ctl_b:
    hide_neutral = st.checkbox("Hide neutral", value=True)
with ctl_c:
    st.markdown(
        f'<p class="mi-note">Episode runs {df.start_s.min() / 60:.0f}–{df.start_s.max() / 60:.0f} min · '
        f'{(df.start_s.max() // 60 // bin_min) + 1} bins</p>',
        unsafe_allow_html=True,
    )

tr = trend_table(out["minute"], out["predicted_emotion"], labels, bin_min)
trd = tr[tr.emotion != "neutral"] if hide_neutral else tr

trend = (
    alt.Chart(trd)
    .mark_line(point=alt.OverlayMarkDef(size=45, filled=True, stroke=ui.BG, strokeWidth=1.5), strokeWidth=1.6)
    .encode(
        x=alt.X("bin_start_min:Q", title="minute at start of bin",
                axis=alt.Axis(values=list(range(0, int(df.start_s.max() / 60) + bin_min, bin_min)))),
        y=alt.Y("share:Q", title="share of clips", axis=alt.Axis(format="%", tickCount=5)),
        color=alt.Color("emotion:N", scale=COLOR_SCALE, title=None,
                        sort=[e for e in ORDER if not hide_neutral or e != "neutral"]),
        tooltip=[
            alt.Tooltip("bin:N", title="bin (min)"),
            alt.Tooltip("emotion:N", title="emotion"),
            alt.Tooltip("share:Q", title="share", format=".1%"),
        ],
    )
    .interactive()
)
st.altair_chart(ui.style_chart(trend, 330), use_container_width=True)

clips = (
    alt.Chart(out)
    .mark_circle(size=80, stroke=ui.BG, strokeWidth=1)
    .encode(
        x=alt.X("minute:Q", title="minute"),
        y=alt.Y("predicted_emotion:N", title=None, sort=ORDER),
        color=alt.Color("predicted_emotion:N", scale=COLOR_SCALE, legend=None),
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
st.altair_chart(ui.style_chart(clips, 340), use_container_width=True)
st.markdown(
    '<p class="mi-note">One dot per clip; opacity follows the confidence, so faint dots are '
    'the clips the model is least sure about. Hover for the transcript.</p>',
    unsafe_allow_html=True,
)

# ── 04 predictions ───────────────────────────────────────────────────────────
st.markdown(ui.section("04", "Predictions", f"{len(out)} rows · sorted by start time"), unsafe_allow_html=True)

cols = ["clip"] + (["speaker"] if "speaker" in out.columns else []) + [
    "time", "minute", "predicted_emotion", "confidence", "transcript",
]
st.dataframe(
    out[cols],
    hide_index=True,
    use_container_width=True,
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
dl_col, _ = st.columns([1, 2.2], gap="medium")
with dl_col:
    st.download_button(
        "Download predictions (CSV)",
        out.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"{Path(uploaded.name).stem}_predictions.csv",
        mime="text/csv",
    )

# ── 05 evidence ──────────────────────────────────────────────────────────────
st.markdown(ui.section("05", "Evidence", "held-out evaluation, from the phase 2 report"), unsafe_allow_html=True)

figures = [
    ("cm_emotion.png", "Row-normalised test confusion: best human-trained model, 12 classes (left) "
                       "and best Qwen-trained model, 7 classes (right)."),
    ("qwen_vs_human.png", "How Qwen labels each human emotion (row-normalised). Almost every "
                          "emotion collapses to neutral."),
    ("label_budget.png", "Test macro-F1 (7 classes) against the share of training episodes with "
                         "human labels."),
    ("trend_nonneutral.png", "Share of non-neutral clips per 5-minute bin and genre, from Qwen "
                             "labels (orange) and human labels (blue), with 95% CIs."),
    ("ae_maps.png", "2-D autoencoder codes of all clips, coloured by human emotion (top) and "
                    "genre (bottom), for the four embeddings."),
]
available = [(p, c) for p, c in figures if (FIG_DIR / p).exists()]
if available:
    for start in range(0, len(available), 3):
        chunk = available[start:start + 3]
        cols = st.columns(len(chunk), gap="medium")
        for col, (path, caption) in zip(cols, chunk):
            with col:
                st.image(str(FIG_DIR / path), caption=caption)
    st.markdown(
        '<p class="mi-note">Figures are rendered from the phase 2 report. The app does not '
        'retrain or recalibrate; it applies the shipped weights.</p>',
        unsafe_allow_html=True,
    )

st.markdown(
    ui.footer(
        f"Confidences are relative, not calibrated — held-out macro-F1 is {sel['test_macro_f1']:.3f} "
        "on 12 classes, so read them as a ranking, not a probability of being right.",
        f"{cfg['encoder']} · MLP {cfg['arch']['hidden'][0]}→{cfg['arch']['hidden'][1]} · {len(labels)} labels",
    ),
    unsafe_allow_html=True,
)
