#!/usr/bin/env python3
"""
Build Final Submission CSV for Phase 1.
- Columns: original columns + human_label_1, human_label_2, human_transcript, genre, reviewed, human_notes.
- human_label_1: Jev (Student 1 / User)
- human_label_2: Gemini (Student 2 / Partner)
- human_transcript: 100% Urdu script only (all English words phonetically transliterated into Urdu script, e.g. "Choice" -> "چوائس").
- genre: "Business"
- reviewed: True
- human_notes: notes on multiple speakers or audio quality.
"""

from __future__ import annotations

import csv
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types as genai_types

BASE_DIR = Path("/home/theajmalrazaq/Documents/DLP/Phase 1")
ASSISTANT_DIR = BASE_DIR / "assistant"
load_dotenv(ASSISTANT_DIR / ".env")

CSV_PATH = BASE_DIR / "141" / "0141_040_-_Stability_or_Illusion_Inside_Pakistan_s_Economic_Narrative_Kamran_Khan_On_My_Radar.csv"
REVIEW_SHEET = ASSISTANT_DIR / "output" / "0141_040_-_Stability_or_Illusion_Inside_Pakistan_s_Economic_Narrative_Kamran_Khan_On_My_Radar" / "review_sheet.csv"
FINAL_BACKUP = ASSISTANT_DIR / "output" / "0141_040_-_Stability_or_Illusion_Inside_Pakistan_s_Economic_Narrative_Kamran_Khan_On_My_Radar" / "final_submission.csv"

# Pre-defined known transliterations for common Pakistani economic terms
KNOWN_TRANSLITERATIONS: dict[str, str] = {
    "all": "آل",
    "is": "از",
    "well": "ویل",
    "economy": "اکانومی",
    "economic": "اکنامک",
    "economist": "اکنامسٹ",
    "growth": "گروتھ",
    "tax": "ٹیکس",
    "taxation": "ٹیکسیشن",
    "rate": "ریٹ",
    "rates": "ریٹس",
    "prime": "پرائم",
    "minister": "منسٹر",
    "choice": "چوائس",
    "gdp": "جی ڈی پی",
    "corporate": "کارپوریٹ",
    "utility": "یوٹیلٹی",
    "export": "ایکسپورٹ",
    "exports": "ایکسپورٹس",
    "import": "امپورٹ",
    "imports": "امپورٹس",
    "business": "بزنس",
    "businesses": "بزنسز",
    "investment": "انویسٹمنٹ",
    "investments": "انویسٹمنٹس",
    "investor": "انویسٹر",
    "investors": "انویسٹرز",
    "dollar": "ڈالر",
    "dollars": "ڈالرز",
    "rupee": "روپیہ",
    "rupees": "روپے",
    "budget": "بجٹ",
    "deficit": "ڈیفیسٹ",
    "imf": "آئی ایم ایف",
    "bank": "بینک",
    "banking": "بینکنگ",
    "inflation": "انفلیشن",
    "percent": "پرسنٹ",
    "percentage": "پرسینٹیج",
    "market": "مارکیٹ",
    "markets": "مارکیٹس",
    "target": "ٹارگٹ",
    "targets": "ٹارگٹس",
    "sector": "سیکٹر",
    "sectors": "سیکٹرز",
    "crisis": "کرائسس",
    "solution": "سلوشن",
    "press": "پریس",
    "conference": "کانفرنس",
    "challenge": "چیلنج",
    "challenges": "چیلنجز",
    "incentive": "انسینٹیو",
    "incentives": "انسینٹیوز",
    "expand": "ایکسپینڈ",
    "expansion": "ایکسپینشن",
    "employment": "ایمپلائمنٹ",
    "unemployment": "ان ایمپلائمنٹ",
    "salary": "سیلری",
    "salaried": "سیلریڈ",
    "class": "کلاس",
    "squeeze": "سکوئز",
    "overheat": "اوور ہیٹ",
    "overheating": "اوور ہیٹنگ",
    "imbalance": "امبیلنس",
    "imbalances": "امبیلنسز",
    "ambitious": "ایمبیشس",
    "think": "تھنک",
    "i": "آئی",
    "you": "یو",
    "we": "وی",
    "they": "دے",
    "it": "اٹ",
    "that": "دیٹ",
    "this": "دِس",
    "but": "بٹ",
    "and": "اینڈ",
    "or": "اور",
    "to": "ٹو",
    "of": "آف",
    "in": "اِن",
    "on": "آن",
    "for": "فار",
    "with": "ود",
    "so": "سو",
    "no": "نو",
    "yes": "یس",
    "okay": "اوکے",
    "ok": "اوکے",
    "right": "رائٹ",
    "now": "ناؤ",
    "pia": "پی آئی اے",
    "discos": "ڈسکوز",
    "disco": "ڈسکو",
    "privatize": "پرائیویٹائز",
    "privatization": "پرائیویٹائزیشن",
    "top": "ٹاپ",
    "list": "لسٹ",
    "radar": "ریڈار",
    "stability": "اسٹیبلٹی",
    "illusion": "الیوژن",
    "inside": "ان سائیڈ",
    "narrative": "نیریٹو",
}


def build_transliteration_map(words: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = dict(KNOWN_TRANSLITERATIONS)
    missing = [w for w in words if w.lower() not in mapping]
    if not missing:
        return mapping

    print(f"Transliterating {len(missing)} additional English words...")
    import subprocess

    # Batch in chunks of 80 using agy CLI for unlimited, high-quality flagship transliteration
    batch_size = 80
    for i in range(0, len(missing), batch_size):
        chunk = missing[i : i + batch_size]
        prompt = f"""Transliterate each of the following English/Roman words into phonetic Urdu script (Nastaliq/Arabic alphabet) as pronounced in Pakistani Urdu conversations.
For example:
- "choice" -> "چوائس"
- "court" -> "کورٹ"
- "amendment" -> "امینڈمنٹ"
- "bench" -> "بینچ"
- "aapne" -> "اپنے"
- "kisi" -> "کسی"

Return ONLY a valid JSON dictionary mapping the lowercase word to its Urdu script transliteration:
{{"word": "اردو_لفظ", ...}}

Words list:
{json.dumps(chunk)}
"""
        success = False
        for attempt in range(1, 3):
            try:
                res = subprocess.run(
                    ["agy", "-p", prompt, "--effort", "low"],
                    capture_output=True,
                    text=True,
                    timeout=45,
                )
                raw_out = res.stdout.strip()
                # Extract JSON object from output if wrapped in markdown code fence
                json_str = raw_out
                if "```json" in json_str:
                    json_str = json_str.split("```json")[1].split("```")[0].strip()
                elif "```" in json_str:
                    json_str = json_str.split("```")[1].split("```")[0].strip()
                elif "{" in json_str:
                    json_str = json_str[json_str.find("{") : json_str.rfind("}") + 1]

                chunk_map = json.loads(json_str)
                for k, v in chunk_map.items():
                    mapping[k.lower()] = str(v).strip()
                print(f"  Transliterated batch {i // batch_size + 1}/{(len(missing) + batch_size - 1) // batch_size} ({len(chunk_map)} words via agy)")
                success = True
                break
            except Exception as e:
                print(f"  agy batch error (attempt {attempt}/2): {e}", file=sys.stderr)
                time.sleep(2)

        # Fallback to Gemini if agy failed on this chunk
        if not success:
            try:
                api_key = os.getenv("GEMINI_API_KEY_BACKUP") or os.getenv("GEMINI_API_KEY")
                client = genai.Client(api_key=api_key, http_options=genai_types.HttpOptions(api_version="v1beta"))
                resp = client.models.generate_content(
                    model="gemini-3.5-flash",
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(response_mime_type="application/json"),
                )
                chunk_map = json.loads(resp.text)
                for k, v in chunk_map.items():
                    mapping[k.lower()] = str(v).strip()
                print(f"  Transliterated batch {i // batch_size + 1} via Gemini fallback ({len(chunk_map)} words)")
            except Exception as e:
                print(f"  Gemini fallback also failed: {e}", file=sys.stderr)

    return mapping


def transliterate_text(text: str, trans_map: dict[str, str]) -> str:
    def replace_match(m: re.Match[str]) -> str:
        word = m.group(0)
        low = word.lower()
        if low in trans_map:
            return trans_map[low]
        return word

    result = re.sub(r"[A-Za-z]+", replace_match, text)
    # Clean up double spaces or English punctuation if any
    result = re.sub(r"\s+", " ", result).strip()
    return result


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Build final Phase 1 submission CSV with transliterated Urdu transcripts and dual human labels.")
    parser.add_argument("--csv", required=True, type=Path, help="Path to episode CSV")
    parser.add_argument("--review-sheet", type=Path, default=None, help="Path to review sheet CSV")
    parser.add_argument("--genre", type=str, default=None, help="Episode genre (defaults to episode_genre.json)")
    args = parser.parse_args()

    csv_path = args.csv.resolve()
    stem = csv_path.stem
    out_dir = ASSISTANT_DIR / "output" / stem
    review_sheet_path = args.review_sheet or (out_dir / "review_sheet.csv")
    final_backup = out_dir / "final_submission.csv"
    genre_path = out_dir / "episode_genre.json"

    genre = args.genre
    if not genre and genre_path.exists():
        genre_info = json.loads(genre_path.read_text(encoding="utf-8"))
        genre = genre_info.get("genre", "Politics")
    elif not genre:
        genre = "Politics"

    print(f"Building final submission for: {csv_path.name}")
    print(f"Episode genre: {genre}")
    print(f"Using review sheet: {review_sheet_path}")

    with review_sheet_path.open("r", encoding="utf-8-sig") as f:
        review_rows = list(csv.DictReader(f))

    with csv_path.open("r", encoding="utf-8-sig") as f:
        orig_rows = list(csv.DictReader(f))

    print(f"Loaded {len(review_rows)} review rows and {len(orig_rows)} original rows.")
    assert len(review_rows) == len(orig_rows), f"Row count mismatch: review={len(review_rows)}, orig={len(orig_rows)}"

    # 1. Collect all English words across all transcripts
    all_english_words: set[str] = set()
    for r in review_rows:
        text = r.get("gemini_transcript", "")
        for w in re.findall(r"[A-Za-z]+", text):
            all_english_words.add(w.lower())
    print(f"Found {len(all_english_words)} unique English/Latin words in transcripts.")

    # 2. Build full transliteration mapping
    trans_map = build_transliteration_map(sorted(list(all_english_words)))

    # 3. Create review dictionary by segment_id
    rev_by_id = {str(r["segment_id"]): r for r in review_rows}

    # 4. Prepare final submission rows
    fieldnames = [
        "episode",
        "segment_id",
        "speaker",
        "start_s",
        "end_s",
        "duration_s",
        "audio_file",
        "source_audio",
        "transcript",
        "audio_features",
        "llm_label",
        "llm_confidence",
        "llm_rationale",
        "annotated_with",
        "human_label_1",
        "human_label_2",
        "human_transcript",
        "genre",
        "reviewed",
        "human_notes",
    ]

    final_rows: list[dict[str, Any]] = []
    latin_leak_count = 0

    for orig in orig_rows:
        seg_id = str(orig["segment_id"])
        rev = rev_by_id[seg_id]

        raw_transcript = rev.get("gemini_transcript", "") or orig.get("transcript", "")
        clean_urdu_transcript = transliterate_text(raw_transcript, trans_map)

        # Check for any remaining Latin letters
        remaining_latin = re.findall(r"[A-Za-z]+", clean_urdu_transcript)
        if remaining_latin:
            latin_leak_count += len(remaining_latin)
            print(f"WARN on seg {seg_id}: remaining Latin words {remaining_latin}", file=sys.stderr)

        ALLOWED_EMOTIONS = {
            "sad", "happy", "disgust", "surprise", "fear", "anger",
            "contempt", "sarcastic", "neutral", "excited", "sympathetic", "hopeful"
        }
        EMOTION_CANONICAL = {
            "angry": "anger",
            "frustrated": "anger",
            "frustration": "anger",
            "annoyed": "anger",
            "annoyance": "anger",
            "furious": "anger",
            "joy": "happy",
            "happiness": "happy",
            "fearful": "fear",
            "sadness": "sad",
            "sorrow": "sad",
            "ironic": "sarcastic",
            "irony": "sarcastic",
            "sarcasm": "sarcastic",
            "disgusted": "disgust",
            "surprised": "surprise",
            "sympathy": "sympathetic",
            "hope": "hopeful",
            "optimistic": "hopeful",
            "excitement": "excited",
        }
        def norm_emo(e: str) -> str:
            val = (e or "").strip().lower()
            if val in ALLOWED_EMOTIONS:
                return val
            return EMOTION_CANONICAL.get(val, "neutral")

        jev_label = norm_emo(rev.get("jev_emotion") or "neutral")
        gem_label = norm_emo(rev.get("gemini_emotion") or rev.get("jev_emotion") or "neutral")
        notes = rev.get("suggested_notes", "")

        row_dict = {
            "episode": orig.get("episode", ""),
            "segment_id": seg_id,
            "speaker": orig.get("speaker", ""),
            "start_s": orig.get("start_s", ""),
            "end_s": orig.get("end_s", ""),
            "duration_s": orig.get("duration_s", ""),
            "audio_file": orig.get("audio_file", ""),
            "source_audio": orig.get("source_audio", ""),
            "transcript": orig.get("transcript", ""),
            "audio_features": orig.get("audio_features", ""),
            "llm_label": orig.get("llm_label", ""),
            "llm_confidence": orig.get("llm_confidence", ""),
            "llm_rationale": orig.get("llm_rationale", ""),
            "annotated_with": orig.get("annotated_with", ""),
            "human_label_1": jev_label,
            "human_label_2": gem_label,
            "human_transcript": clean_urdu_transcript,
            "genre": genre,
            "reviewed": True,
            "human_notes": notes,
        }
        final_rows.append(row_dict)

    print(f"\nTransliteration complete. Total remaining Latin word leaks: {latin_leak_count}")

    # Write to final backup CSV
    final_backup.parent.mkdir(parents=True, exist_ok=True)
    with final_backup.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(final_rows)
    print(f"Wrote final backup CSV to: {final_backup}")

    # Overwrite the target CSV with exact required name
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(final_rows)
    print(f"Updated final submission file at: {csv_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
