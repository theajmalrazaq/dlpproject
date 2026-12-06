# Urdu Podcast Emotion Analyzer (Streamlit)

Predicts one of 12 emotions for every clip of a transcribed Urdu podcast episode and plots the emotion trend.

* Encoder: `intfloat/multilingual-e5-base` (downloaded from the Hugging Face Hub at start-up)
* Classifier: MLP trained on human labels (weights in `model/`)

Run locally: `pip install -r requirements.txt && streamlit run app.py`

Input: CSV with at least the columns `start_s` (seconds) and `transcript` (Urdu text).
If there is no `transcript` column, the app uses `human_transcript` instead (as in the released episode CSVs),
so an episode CSV from the dataset can be uploaded unchanged.
This repository contains only code and trained weights, no project data.
