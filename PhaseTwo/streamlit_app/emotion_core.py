"""Inference code shared by the Streamlit app and the notebook test."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from transformers import AutoModel, AutoTokenizer

REQUIRED_COLUMNS = ["start_s", "transcript"]


class MLP(nn.Module):
    """Same architecture as the MLP trained in the project notebook."""
    def __init__(self, d_in, n_cls, hidden=(512, 256), p=0.3):
        super().__init__()
        layers, d = [], d_in
        for h in hidden:
            layers += [nn.Linear(d, h), nn.BatchNorm1d(h), nn.GELU(), nn.Dropout(p)]
            d = h
        layers.append(nn.Linear(d, n_cls))
        self.net = nn.Sequential(*layers)

    def forward(self, x):
        return self.net(x)


def load_bundle(model_dir=None):
    if model_dir is None:
        model_dir = Path(__file__).resolve().parent / "model"
    model_dir = Path(model_dir)
    cfg = json.loads((model_dir / "config.json").read_text())
    tok = AutoTokenizer.from_pretrained(cfg["encoder"])
    enc = AutoModel.from_pretrained(cfg["encoder"]).eval()
    n = len(cfg["labels"])
    if cfg["arch"]["type"] == "mlp":
        head = MLP(enc.config.hidden_size, n, tuple(cfg["arch"]["hidden"]), cfg["arch"]["dropout"])
    else:
        head = nn.Linear(enc.config.hidden_size, n)
    head.load_state_dict(torch.load(model_dir / "head.pt", map_location="cpu"))
    head.eval()
    sc = np.load(model_dir / "scaler.npz")
    return {"cfg": cfg, "tok": tok, "enc": enc, "head": head, "mu": sc["mu"], "sd": sc["sd"]}


@torch.no_grad()
def embed_texts(bundle, texts, batch_size=16, progress=None):
    cfg, tok, enc = bundle["cfg"], bundle["tok"], bundle["enc"]
    texts = [cfg["prefix"] + str(t) for t in texts]
    order = np.argsort([len(t) for t in texts])[::-1]
    out = np.zeros((len(texts), enc.config.hidden_size), np.float32)
    for i in range(0, len(texts), batch_size):
        idx = order[i:i + batch_size]
        batch = tok([texts[j] for j in idx], padding=True, truncation=True, max_length=cfg["max_len"], return_tensors="pt")
        h = enc(**batch).last_hidden_state
        if cfg["pooling"] == "cls":
            v = h[:, 0]
        else:
            m = batch["attention_mask"].unsqueeze(-1).float()
            v = (h * m).sum(1) / m.sum(1).clamp(min=1)
        out[idx] = v.numpy()
        if progress is not None:
            progress(min(1.0, (i + len(idx)) / len(texts)))
    return out


@torch.no_grad()
def predict(bundle, texts, progress=None):
    X = embed_texts(bundle, texts, progress=progress)
    Xs = torch.tensor((X - bundle["mu"]) / bundle["sd"], dtype=torch.float32)
    P = torch.softmax(bundle["head"](Xs), 1).numpy()
    labels = np.array(bundle["cfg"]["labels"])
    return labels[P.argmax(1)], P


TRANSCRIPT_ALIASES = ["human_transcript", "gemini_transcript", "text", "urdu_transcript"]


def normalize_columns(df):
    """trim header whitespace and map a known transcript column onto 'transcript' if it is missing"""
    df = df.rename(columns=lambda c: str(c).strip())
    if "transcript" not in df.columns:
        for alias in TRANSCRIPT_ALIASES:
            if alias in df.columns:
                df = df.rename(columns={alias: "transcript"})
                break
    return df


def validate(df):
    """returns a list of error messages (empty if the CSV can be used)"""
    errors = []
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        errors.append(f"Missing required column(s): {', '.join(missing)}. "
                      f"The CSV must contain at least: {', '.join(REQUIRED_COLUMNS)}. Found: {', '.join(map(str, df.columns))}.")
        return errors
    if pd.to_numeric(df["start_s"], errors="coerce").isna().any():
        errors.append("Column 'start_s' must contain numbers (seconds from the start of the episode) in every row.")
    if df["transcript"].fillna("").astype(str).str.strip().eq("").all():
        errors.append("Column 'transcript' is empty.")
    return errors


def trend_table(minutes, labels, all_labels, bin_min=5):
    """share of each emotion per bin_min-minute bin (long format)"""
    d = pd.DataFrame({"bin": (np.asarray(minutes) // bin_min).astype(int), "emotion": labels})
    sh = d.groupby("bin")["emotion"].value_counts(normalize=True).unstack(fill_value=0).reindex(columns=all_labels, fill_value=0)
    sh.index = [f"{b * bin_min}-{(b + 1) * bin_min}" for b in sh.index]
    sh["bin_start_min"] = [int(s.split("-")[0]) for s in sh.index]
    return sh.reset_index(names="bin").melt(id_vars=["bin", "bin_start_min"], var_name="emotion", value_name="share")
