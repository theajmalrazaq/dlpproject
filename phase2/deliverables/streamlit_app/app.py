import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from emotion_core import load_bundle, normalize_columns, predict, trend_table, validate

st.set_page_config(page_title="Urdu Podcast Emotion Analyzer", page_icon="🎙️", layout="wide")

EMO_COLORS = {"neutral": "#9e9e9e", "anger": "#d62728", "happy": "#2ca02c", "sad": "#1f77b4", "fear": "#9467bd",
              "surprise": "#ff7f0e", "disgust": "#8c564b", "contempt": "#e377c2", "sarcastic": "#bcbd22",
              "excited": "#17becf", "sympathetic": "#6baed6", "hopeful": "#98df8a"}


@st.cache_resource(show_spinner="Loading the text encoder and the emotion model (first run only)...")
def get_bundle():
    return load_bundle(Path(__file__).resolve().parent / "model")


st.title("🎙️ Urdu Podcast Emotion Analyzer")
st.caption("Upload a transcribed podcast episode (CSV with at least the columns `start_s` and `transcript`; "
           "`human_transcript` is also accepted). "
           "Every clip gets one of 12 emotions; the trend shows the share of each emotion per 5-minute bin.")

bundle = get_bundle()
with st.sidebar:
    st.header("Model")
    sel = bundle["cfg"]["selected"]
    st.write(f"Encoder: `{bundle['cfg']['encoder']}`")
    st.write(f"Classifier: {sel['model']} on {sel['embedding']} embeddings")
    st.write(f"Held-out macro-F1 (12 classes): {sel['test_macro_f1']:.3f}")
    bin_min = st.slider("Trend bin size (minutes)", 1, 15, 5)

uploaded = st.file_uploader("Episode CSV", type=["csv"])
if uploaded is None:
    st.info("Waiting for a CSV file.")
    st.stop()

try:
    df = pd.read_csv(uploaded, encoding="utf-8-sig")
except Exception as e:
    st.error(f"Could not read the file as CSV: {e}")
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
st.success(f"{len(df)} clips, {df.start_s.max() / 60:.1f} minutes.")

bar = st.progress(0.0, text="Embedding and classifying clips...")
t0 = time.time()
labels, P = predict(bundle, df["transcript"].tolist(),
                    progress=lambda f: bar.progress(f, text=f"Embedding and classifying clips... {f:.0%}"))
bar.progress(1.0, text=f"Done in {time.time() - t0:.1f} s")

out = pd.DataFrame({"clip": range(1, len(df) + 1), "start_s": df["start_s"], "minute": (df["start_s"] / 60).round(2),
                    "predicted_emotion": labels, "confidence": P.max(1).round(3), "transcript": df["transcript"]})
for col in ["segment_id", "speaker"]:
    if col in df.columns:
        out.insert(1, col, df[col])

c1, c2, c3 = st.columns(3)
c1.metric("Clips", len(out))
c2.metric("Non-neutral clips", f"{(out.predicted_emotion != 'neutral').mean():.0%}")
c3.metric("Most frequent non-neutral emotion",
          out.loc[out.predicted_emotion != "neutral", "predicted_emotion"].mode().iat[0]
          if (out.predicted_emotion != "neutral").any() else "-")

st.subheader("Emotion trend over the podcast")
tr = trend_table(out["minute"], out["predicted_emotion"], bundle["cfg"]["labels"], bin_min)
scale = alt.Scale(domain=list(EMO_COLORS), range=list(EMO_COLORS.values()))
hide_neutral = st.checkbox("Hide neutral in the trend chart", value=True)
trd = tr[tr.emotion != "neutral"] if hide_neutral else tr
chart = (alt.Chart(trd).mark_line(point=True)
         .encode(x=alt.X("bin_start_min:Q", title="minute (start of bin)"),
                 y=alt.Y("share:Q", title="share of clips", axis=alt.Axis(format="%")),
                 color=alt.Color("emotion:N", scale=scale),
                 tooltip=["bin", "emotion", alt.Tooltip("share:Q", format=".0%")])
         .properties(height=330))
st.altair_chart(chart, use_container_width=True)

st.subheader("Per-clip emotion timeline")
order = bundle["cfg"]["labels"]
timeline = (alt.Chart(out).mark_circle(size=70)
            .encode(x=alt.X("minute:Q", title="minute"),
                    y=alt.Y("predicted_emotion:N", sort=order, title=None),
                    color=alt.Color("predicted_emotion:N", scale=scale, legend=None),
                    opacity=alt.Opacity("confidence:Q", legend=None),
                    tooltip=["clip", "minute", "predicted_emotion", "confidence", "transcript"])
            .properties(height=360))
st.altair_chart(timeline, use_container_width=True)

st.subheader("Predictions")
st.dataframe(out, use_container_width=True, height=420)
st.download_button("Download predictions as CSV", out.to_csv(index=False).encode("utf-8-sig"),
                   file_name="emotion_predictions.csv", mime="text/csv")
