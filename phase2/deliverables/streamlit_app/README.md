# Urdu Podcast Emotion Analyzer (Streamlit)

Predicts one of 12 emotions for every clip of a transcribed Urdu podcast episode and plots the emotion trend over the episode.

- **Encoder:** `intfloat/multilingual-e5-base` (mean pooling, `"query: "` prefix). It is downloaded from the Hugging Face Hub when the app starts.
- **Classifier:** our PyTorch MLP (512 → 256, GELU, dropout 0.3), trained on the human 12-class labels. Seed 1 was chosen on the validation episodes: validation macro-F1 0.183, test macro-F1 0.206.
- **Speed:** a 149-clip held-out episode took 22.3 s on 2 CPU threads, and loading the model took 3.8 s.

## Files

| file | content |
|---|---|
| `app.py` | Streamlit user interface: upload, validation, progress bar, trend chart, timeline, CSV download |
| `emotion_core.py` | inference code: model loading, embedding, prediction, 5-minute trend table, CSV validation |
| `requirements.txt` | CPU-only dependencies |
| `model/` | `head.pt`, `scaler.npz`, `config.json`. **Copy these from the Kaggle output** `/kaggle/working/streamlit_app/model/` (or from `streamlit_app.zip`) |

This repository holds only code and trained weights. It holds no project data, audio or labels, as the course data rule requires. The `.gitignore` blocks `*.csv` and `*.mp3`.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Push this folder, with the `model/` files, to a new GitHub repository.
2. Go to <https://share.streamlit.io>, choose *Create app*, select the repository, branch `main` and main file `app.py`, then *Deploy*.
3. Upload an episode CSV that has at least the columns `start_s` (seconds) and `transcript` (Urdu text). For the report, use `demo_test_episode.csv` from the Kaggle output, a test episode that was not used in training. Do not commit that file.

## Input and output

- **Input:** a CSV with `start_s` and `transcript`. If a column is missing, the app shows an error message that names it.
- **Output:** a table with the predicted emotion and confidence for every clip (downloadable as CSV), a chart of the share of each emotion per bin (5 minutes by default, adjustable), and a timeline of the emotion of each clip.
