#!/usr/bin/env python3
"""
Phase 1 Urdu Podcast Annotation Assistant (ElevenLabs Scribe + Gemini Native Audio + Jev TypeSafe AI).

Generates a resumable side-by-side review sheet to assist human annotation in the Colab notebook.
- Never modifies the original submission CSV.
- Never feeds Qwen's `llm_label` to Gemini or Jev (prevents anchoring to Qwen's `neutral` bias).
- Verifies that audio_segments filenames match the CSV before processing.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from elevenlabs.client import ElevenLabs
from google import genai
from google.genai import types as genai_types
from pydantic import BaseModel, Field
from typesafe_sdk import Choice, Noul, TypeSafeClient

EMOTION_CRITERIA: dict[str, str] = {
    "sad": "Grief, sorrow, disappointment, heaviness, or low, subdued vocal energy.",
    "happy": "Warmth, amusement, cheerfulness, smiling voice, or genuine pleasure.",
    "disgust": "Revulsion, distaste, or strong moral/visceral disapproval in the voice.",
    "surprise": "Shock, astonishment, disbelief, or sudden raised pitch/reaction to unexpected info.",
    "fear": "Anxiety, worry, alarm, dread, or apprehension about danger or bad outcomes.",
    "anger": "Frustration, outrage, sharpness, forceful/raised voice, or indignation.",
    "contempt": "Looking down on a person, institution, or group; condescending, dismissive, mocking superiority.",
    "sarcastic": "Words say one thing while vocal tone/context clearly means the opposite (ironic praise, bitter mockery).",
    "neutral": "Calm, matter-of-fact, informational delivery with NO clear emotional coloring. Do NOT pick neutral as a safe default when emotion is audible.",
    "excited": "High energy, fast/animated delivery with positive anticipation or enthusiasm.",
    "sympathetic": "Caring, softer, empathetic tone toward someone else's hardship or suffering.",
    "hopeful": "Optimism, constructive encouragement, or positive expectation about a future outcome.",
}

GENRE_CRITERIA: dict[str, str | None] = {
    "Sports": "Cricket, football, athletics, sports commentary or analysis.",
    "Crime": "True crime, investigations, law enforcement, criminal cases.",
    "Politics": "Government, elections, political parties, foreign policy, political commentary.",
    "Showbiz": "Film, TV, dramas, celebrities, entertainment industry.",
    "Religious": "Islamic or religious discussions, spirituality, theology.",
    "Business": "Economy, markets, taxes, startups, finance, macroeconomic policy, entrepreneurship.",
    "Music": "Songs, musicians, music production, singing.",
    "Social Cultural issues": "Society, family, norms, culture, social problems, civic life.",
    "Health": "Medicine, mental health, healthcare, diseases, doctors.",
    "Education": "Schools, universities, learning, career/academic advice.",
    "Fitness": "Exercise, gym, diet, nutrition, physical training.",
    "Information Technology": "Software, AI, tech industry, cybersecurity, gadgets.",
    "Traveling": "Tourism, travel stories, destinations, vlogs.",
    "Food": "Cooking, restaurants, recipes, culinary culture.",
}


class GeminiClipAnalysis(BaseModel):
    human_transcript: str = Field(
        description=(
            "Verbatim Urdu-script transcript of exactly what is spoken in the audio. "
            "Fix wrong, missing, or repeated Urdu words from the original transcript. "
            "Keep Urdu script (Nastaliq/Arabic script) and the speaker's exact words; "
            "do NOT rephrase, summarize, translate, or polish grammar. "
            "If the original transcript is already accurate, return it unchanged."
        )
    )
    vocal_tone_and_prosody: str = Field(
        description=(
            "Concise English description of HOW the speaker sounds in the audio: "
            "pitch inflection, pace, emphasis, sarcasm/irony cues, sighs/laughs, "
            "frustration, condescension, warmth, energy level, or flat/matter-of-fact delivery."
        )
    )
    gemini_emotion: str = Field(
        description=(
            "Best single emotion label based primarily on how the speaker SOUNDS. "
            "Must be one of: sad, happy, disgust, surprise, fear, anger, contempt, "
            "sarcastic, neutral, excited, sympathetic, hopeful."
        )
    )
    audio_notes: str = Field(
        default="",
        description=(
            "Optional brief note ONLY if something unusual occurs: mixed/multiple speakers, "
            "cut-off speech, unclear/noisy audio, overlapping voices, or laughter. Empty string otherwise."
        ),
    )


def load_csv_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def validate_audio_alignment(rows: list[dict[str, str]], base_dir: Path) -> tuple[int, list[str]]:
    missing: list[str] = []
    matched = 0
    for row in rows:
        rel_audio = row.get("audio_file", "").strip()
        if not rel_audio:
            missing.append(f"segment {row.get('segment_id')}: empty audio_file")
            continue
        candidate = base_dir / rel_audio
        if candidate.exists():
            matched += 1
        else:
            missing.append(f"segment {row.get('segment_id')}: {candidate.name}")
    return matched, missing


def run_elevenlabs_scribe(
    clients: list[ElevenLabs],
    audio_path: Path,
    model_id: str = "scribe_v2",
) -> dict[str, Any]:
    last_err: Exception | None = None
    for idx, client in enumerate(clients):
        try:
            with audio_path.open("rb") as f:
                resp = client.speech_to_text.convert(
                    file=f,
                    model_id=model_id,
                    language_code="urd",
                    diarize=True,
                    tag_audio_events=True,
                )
            text = getattr(resp, "text", "") or ""
            words = getattr(resp, "words", None) or []
            speakers = sorted({getattr(w, "speaker_id", None) for w in words if getattr(w, "speaker_id", None)})
            events = [
                getattr(w, "text", "")
                for w in words
                if getattr(w, "type", None) == "audio_event" and getattr(w, "text", "")
            ]
            return {
                "text": text.strip(),
                "speakers": speakers,
                "audio_events": events,
            }
        except Exception as e:
            last_err = e
            msg = str(e)
            if any(term in msg.lower() for term in ("quota", "credit", "payment", "401", "402", "unauthorized")):
                print(f"  ElevenLabs key {idx+1} credits exhausted, trying next key...", file=sys.stderr)
                continue
            raise
    assert last_err is not None
    raise last_err


def run_gemini_audio(
    clients: list[genai.Client],
    audio_path: Path,
    original_transcript: str,
    scribe_transcript: str | None,
    audio_features: str,
    model: str = "gemini-3.5-flash",
    fallback_models: tuple[str, ...] = ("gemini-3.5-flash-lite",),
) -> GeminiClipAnalysis:
    audio_bytes = audio_path.read_bytes()
    prompt_parts = [
        "You are assisting a human annotator for an Urdu podcast emotion & transcript dataset.",
        "Listen carefully to the attached audio clip.",
        "",
        "RULES FOR TRANSCRIPT (`human_transcript`):",
        "- Correct ONLY where the original transcript differs from what is actually spoken.",
        "- Keep Urdu script (Arabic/Urdu script) and the speaker's exact words (including English loanwords written naturally in Urdu script as spoken, or exact English words if the existing style uses them).",
        "- Do NOT rephrase, summarize, clean up filler words, or improve the speaker's grammar.",
        "- If the original transcript matches the audio accurately, return it identical to the original.",
        "",
        "RULES FOR EMOTION (`gemini_emotion`) AND TONE (`vocal_tone_and_prosody`):",
        "- Judge HOW the speaker sounds (tone, stress, sarcasm, pace, vocal attitude), not just literal words.",
        "- Choose `neutral` ONLY if there is no clear emotion; do not default to neutral.",
        "- Allowed emotions: sad, happy, disgust, surprise, fear, anger, contempt, sarcastic, neutral, excited, sympathetic, hopeful.",
        "- Pay close attention to Pakistani Urdu sarcasm/irony (e.g., saying 'all is well' or 'ماشاءاللہ سب اچھا ہے' mockingly) and contempt vs anger.",
        "",
        f"ORIGINAL TRANSCRIPT:\n{original_transcript}",
    ]
    if scribe_transcript:
        prompt_parts.append(f"\nSECOND ASR REFERENCE (ElevenLabs Scribe — verify against audio):\n{scribe_transcript}")
    if audio_features:
        prompt_parts.append(f"\nSPEAKER-RELATIVE ACOUSTIC FEATURES:\n{audio_features}")

    contents = [
        genai_types.Part.from_bytes(data=audio_bytes, mime_type="audio/mpeg"),
        "\n".join(prompt_parts),
    ]
    config = genai_types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=GeminiClipAnalysis,
        temperature=0.1,
    )

    candidate_models = [model] + [m for m in fallback_models if m != model]
    last_err: Exception | None = None
    for client_idx, client in enumerate(clients):
        for cand_model in candidate_models:
            for attempt in range(1, 4):
                try:
                    response = client.models.generate_content(
                        model=cand_model,
                        contents=contents,
                        config=config,
                    )
                    if response.parsed is not None:
                        parsed = response.parsed
                        if isinstance(parsed, GeminiClipAnalysis):
                            return parsed
                        return GeminiClipAnalysis.model_validate(parsed)
                    return GeminiClipAnalysis.model_validate_json(response.text)
                except Exception as e:
                    last_err = e
                    msg = str(e)
                    if "per day" in msg.lower() or "limit: 20" in msg or "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                        print(f"    Gemini key {client_idx+1} {cand_model} quota exhausted, trying next model/key...")
                        break
                    is_transient = any(code in msg for code in ("503", "UNAVAILABLE", "500", "INTERNAL", "DEADLINE_EXCEEDED"))
                    if is_transient and attempt < 3:
                        wait_s = (5 * attempt)
                        print(f"    Gemini {cand_model} transient error (attempt {attempt}/3), retrying in {wait_s}s...")
                        time.sleep(wait_s)
                        continue
                    print(f"    Gemini {cand_model} failed ({type(e).__name__}), trying next fallback if any...")
                    break
    assert last_err is not None
    raise last_err


def run_jev_classification(
    client: TypeSafeClient,
    *,
    episode: str,
    speaker: str,
    transcript: str,
    audio_features: str,
    vocal_tone_summary: str,
    audio_events: list[str],
    scribe_speakers: list[str],
) -> dict[str, Any]:
    state: dict[str, Any] = {
        "episode": episode,
        "speaker": speaker,
        "urdu_transcript": transcript,
        "speaker_relative_audio_features": audio_features,
    }
    if vocal_tone_summary:
        state["observed_vocal_tone_and_prosody"] = vocal_tone_summary
    if audio_events:
        state["detected_audio_events"] = audio_events
    if len(scribe_speakers) > 1:
        state["diarization_note"] = f"Multiple speaker voices detected: {scribe_speakers}"

    resp = client.system_one(
        state=state,
        questions={
            "emotion": Choice(
                instructions=(
                    "Classify the speaker's primary audible emotion in this Urdu podcast clip. "
                    "Weight vocal tone, prosody, speaker-relative acoustic features, and irony/sarcasm "
                    "heavily over literal words. If observed_vocal_tone_and_prosody explicitly describes "
                    "a calm, informative, analytical, or matter-of-fact delivery without audible emotional "
                    "coloring, choose neutral even if the topic is serious (do not infer fear or anger "
                    "solely from serious subject matter). Conversely, do NOT pick neutral when frustration, "
                    "sarcasm, contempt, excitement, or another emotion is clearly audible."
                ),
                criteria=EMOTION_CRITERIA,
            ),
            "is_sarcastic_or_ironic": Noul(
                instructions=(
                    "Does the speaker use sarcasm or irony (saying positive/polite words with a "
                    "mocking, skeptical, or opposite tone)?"
                )
            ),
            "needs_close_human_listen": Noul(
                instructions=(
                    "Is this clip emotionally ambiguous, borderline between two emotions (e.g., anger "
                    "vs contempt vs sarcastic), or likely to have mixed speakers/unclear audio?"
                )
            ),
        },
    )

    emotion_ans = resp.answers["emotion"]
    sarcasm_ans = resp.answers["is_sarcastic_or_ironic"]
    review_ans = resp.answers["needs_close_human_listen"]

    probs: dict[str, float] = dict(emotion_ans.probabilities)
    ranked = sorted(probs.items(), key=lambda kv: kv[1], reverse=True)
    top2 = " | ".join(f"{label} ({prob:.2f})" for label, prob in ranked[:2])

    return {
        "jev_emotion": emotion_ans.choice,
        "jev_confidence": round(float(emotion_ans.confidence), 4),
        "jev_top2": top2,
        "jev_probabilities": {k: round(float(v), 4) for k, v in ranked},
        "jev_sarcasm_prob": round(float(sarcasm_ans.noul), 4),
        "jev_needs_listen_prob": round(float(review_ans.noul), 4),
        "jev_model": resp.model,
    }


def classify_episode_genre(client: TypeSafeClient, rows: list[dict[str, str]]) -> dict[str, Any]:
    episode_name = rows[0].get("episode", "") if rows else ""
    sample_indices = sorted({0, len(rows) // 4, len(rows) // 2, (3 * len(rows)) // 4, max(0, len(rows) - 1)})
    samples = [rows[i].get("transcript", "")[:350] for i in sample_indices if i < len(rows)]
    resp = client.system_one(
        state={
            "episode_filename": episode_name,
            "sample_urdu_transcripts": samples,
        },
        questions={
            "genre": Choice(
                instructions="Select the single best overall genre for this entire podcast episode.",
                criteria=GENRE_CRITERIA,
            )
        },
    )
    ans = resp.answers["genre"]
    ranked = sorted(ans.probabilities.items(), key=lambda kv: kv[1], reverse=True)
    return {
        "episode": episode_name,
        "genre": ans.choice,
        "confidence": round(float(ans.confidence), 4),
        "top3": {k: round(float(v), 4) for k, v in ranked[:3]},
    }


def word_diff_summary(orig: str, new: str) -> str:
    if orig.strip() == new.strip():
        return ""
    diff = list(difflib.ndiff(orig.split(), new.split()))
    changes = [d for d in diff if d.startswith("- ") or d.startswith("+ ")]
    return " ".join(changes[:30])


def load_cache(cache_path: Path) -> dict[str, dict[str, Any]]:
    cached: dict[str, dict[str, Any]] = {}
    if not cache_path.exists():
        return cached
    with cache_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            cached[str(rec["segment_id"])] = rec
    return cached


def append_cache(cache_path: Path, record: dict[str, Any]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with cache_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_review_sheet(out_csv: Path, rows: list[dict[str, str]], cache: dict[str, dict[str, Any]], genre: str) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "segment_id",
        "speaker",
        "duration_s",
        "audio_file",
        "episode_genre_suggestion",
        "jev_emotion",
        "jev_confidence",
        "jev_top2",
        "gemini_emotion",
        "qwen_llm_label",
        "models_agree",
        "jev_sarcasm_prob",
        "jev_needs_listen_prob",
        "gemini_tone_summary",
        "suggested_notes",
        "transcript_changed",
        "word_diff_summary",
        "original_transcript",
        "gemini_transcript",
        "scribe_transcript",
        "jev_probabilities_json",
    ]
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            seg_id = str(row["segment_id"])
            rec = cache.get(seg_id)
            if not rec:
                continue
            orig_t = row.get("transcript", "")
            gem_t = rec.get("gemini_transcript", orig_t)
            jev_e = rec.get("jev_emotion", "")
            gem_e = rec.get("gemini_emotion", "")
            writer.writerow(
                {
                    "segment_id": seg_id,
                    "speaker": row.get("speaker", ""),
                    "duration_s": row.get("duration_s", ""),
                    "audio_file": row.get("audio_file", ""),
                    "episode_genre_suggestion": genre,
                    "jev_emotion": jev_e,
                    "jev_confidence": rec.get("jev_confidence", ""),
                    "jev_top2": rec.get("jev_top2", ""),
                    "gemini_emotion": gem_e,
                    "qwen_llm_label": row.get("llm_label", ""),
                    "models_agree": bool(jev_e and gem_e and jev_e == gem_e),
                    "jev_sarcasm_prob": rec.get("jev_sarcasm_prob", ""),
                    "jev_needs_listen_prob": rec.get("jev_needs_listen_prob", ""),
                    "gemini_tone_summary": rec.get("gemini_tone_summary", ""),
                    "suggested_notes": rec.get("suggested_notes", ""),
                    "transcript_changed": orig_t.strip() != gem_t.strip(),
                    "word_diff_summary": word_diff_summary(orig_t, gem_t),
                    "original_transcript": orig_t,
                    "gemini_transcript": gem_t,
                    "scribe_transcript": rec.get("scribe_transcript", ""),
                    "jev_probabilities_json": json.dumps(rec.get("jev_probabilities", {}), ensure_ascii=False),
                }
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Urdu Podcast Annotation Assistant (ElevenLabs + Gemini + Jev)")
    parser.add_argument("--csv", required=True, type=Path, help="Path to the Phase 1 episode CSV")
    parser.add_argument(
        "--audio-base-dir",
        type=Path,
        default=None,
        help="Base dir containing the relative `audio_file` paths (defaults to CSV parent dir)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "output",
        help="Directory for cache and review_sheet.csv",
    )
    parser.add_argument("--limit", type=int, default=0, help="Process at most N uncached clips (0 = all)")
    parser.add_argument("--start-segment", type=int, default=1, help="Start from segment_id >= this value")
    parser.add_argument("--gemini-model", default="gemini-3.5-flash", help="Gemini model ID")
    parser.add_argument("--scribe-model", default="scribe_v2", help="ElevenLabs Scribe model ID")
    parser.add_argument("--skip-elevenlabs", action="store_true", help="Skip ElevenLabs Scribe ASR")
    parser.add_argument("--text-only", action="store_true", help="Run Jev only on CSV transcript + audio_features (no audio files needed)")
    parser.add_argument("--delay", type=float, default=0.3, help="Seconds to pause between clips")
    args = parser.parse_args()

    load_dotenv(Path(__file__).resolve().parent / ".env")

    typesafe_key = os.getenv("TYPESAFE_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    elevenlabs_key = os.getenv("ELEVENLABS_API_KEY", "").strip()

    if not typesafe_key:
        print("ERROR: Missing TYPESAFE_API_KEY in .env or environment.", file=sys.stderr)
        return 1
    if not args.text_only and not gemini_key:
        print("ERROR: Missing GEMINI_API_KEY in .env or environment (required unless --text-only).", file=sys.stderr)
        return 1
    if not args.text_only and not args.skip_elevenlabs and not elevenlabs_key:
        print("ERROR: Missing ELEVENLABS_API_KEY in .env or environment (or pass --skip-elevenlabs).", file=sys.stderr)
        return 1

    rows = load_csv_rows(args.csv)
    if not rows:
        print("ERROR: CSV has 0 rows.", file=sys.stderr)
        return 1

    audio_base = args.audio_base_dir or args.csv.parent
    if not args.text_only:
        matched, missing = validate_audio_alignment(rows, audio_base)
        print(f"Audio alignment check: {matched}/{len(rows)} files matched under {audio_base}")
        if matched == 0 or (missing and matched < len(rows) * 0.5):
            print(
                f"ERROR: Audio files do not match the CSV ({len(missing)} missing; e.g. {missing[:3]}).\n"
                "Fix the audio_segments folder first, or pass --text-only to test Jev on transcript+audio_features only.",
                file=sys.stderr,
            )
            return 2

    out_dir = args.out_dir / args.csv.stem
    cache_path = out_dir / "review_cache.jsonl"
    scribe_cache_path = out_dir / "scribe_cache.jsonl"
    genre_path = out_dir / "episode_genre.json"
    review_csv = out_dir / "review_sheet.csv"

    cache = load_cache(cache_path)
    scribe_cache = load_cache(scribe_cache_path)
    print(f"Loaded {len(cache)} cached segments, {len(scribe_cache)} cached Scribe transcripts")

    gemini_keys = [
        k for k in [
            os.getenv("GEMINI_API_KEY", "").strip(),
            os.getenv("GEMINI_API_KEY_BACKUP", "").strip(),
        ] if k
    ]
    gemini_clients = [
        genai.Client(
            api_key=k,
            http_options=genai_types.HttpOptions(api_version="v1beta"),
        )
        for k in gemini_keys
    ] if not args.text_only else []
    print(f"Initialized {len(gemini_clients)} Gemini client(s) with key fallback.")
    elevenlabs_keys = [
        k for k in [
            os.getenv("ELEVENLABS_API_KEY", "").strip(),
            os.getenv("ELEVENLABS_API_KEY_PREV", "").strip(),
        ] if k
    ]
    elevenlabs_clients = [
        ElevenLabs(api_key=k) for k in elevenlabs_keys
    ] if (not args.text_only and not args.skip_elevenlabs) else []
    print(f"Initialized {len(elevenlabs_clients)} ElevenLabs client(s) with key fallback.")

    with TypeSafeClient(api_key=typesafe_key) as jev_client:
        if genre_path.exists():
            genre_info = json.loads(genre_path.read_text(encoding="utf-8"))
        else:
            print("Classifying episode genre with Jev...")
            genre_info = classify_episode_genre(jev_client, rows)
            out_dir.mkdir(parents=True, exist_ok=True)
            genre_path.write_text(json.dumps(genre_info, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Episode genre suggestion: {genre_info['genre']} (conf={genre_info['confidence']}, top3={genre_info['top3']})")

        processed_now = 0
        failed_segments: list[str] = []
        for row in rows:
            seg_id = str(row["segment_id"])
            if int(seg_id) < args.start_segment:
                continue
            if seg_id in cache:
                continue
            if args.limit > 0 and processed_now >= args.limit:
                break

            audio_path = audio_base / row["audio_file"]
            orig_transcript = row.get("transcript", "")
            audio_features = row.get("audio_features", "")
            print(f"\n[Segment {seg_id}/{len(rows)}] {row['audio_file']} ({row.get('duration_s', '?')}s)", flush=True)

            scribe_text = ""
            scribe_speakers: list[str] = []
            audio_events: list[str] = []
            gemini_transcript = orig_transcript
            gemini_tone = ""
            gemini_emotion = ""
            notes_parts: list[str] = []

            try:
                if not args.text_only:
                    if not audio_path.exists():
                        print(f"  WARN: missing audio file {audio_path}, falling back to text-only for this clip.", flush=True)
                        notes_parts.append("Missing local audio file")
                    else:
                        if elevenlabs_clients:
                            if seg_id in scribe_cache:
                                scribe_res = scribe_cache[seg_id]
                                scribe_text = scribe_res["text"]
                                scribe_speakers = scribe_res["speakers"]
                                audio_events = scribe_res["audio_events"]
                                print(f"  Scribe CACHED ({len(scribe_text)} chars, speakers={scribe_speakers})", flush=True)
                            else:
                                try:
                                    scribe_res = run_elevenlabs_scribe(elevenlabs_clients, audio_path, model_id=args.scribe_model)
                                    scribe_text = scribe_res["text"]
                                    scribe_speakers = scribe_res["speakers"]
                                    audio_events = scribe_res["audio_events"]
                                    scribe_entry = {"segment_id": seg_id, **scribe_res}
                                    scribe_cache[seg_id] = scribe_entry
                                    append_cache(scribe_cache_path, scribe_entry)
                                    print(f"  Scribe OK ({len(scribe_text)} chars, speakers={scribe_speakers})", flush=True)
                                except Exception as e:
                                    print(f"  WARN: ElevenLabs Scribe failed: {e}", file=sys.stderr, flush=True)
                                    notes_parts.append(f"Scribe error: {type(e).__name__}")
                            if len(scribe_speakers) > 1:
                                notes_parts.append(f"Multiple speakers detected ({len(scribe_speakers)})")
                            if audio_events:
                                notes_parts.append("Audio events: " + ", ".join(audio_events))

                        if gemini_clients:
                            try:
                                gem_res = run_gemini_audio(
                                    gemini_clients,
                                    audio_path,
                                    original_transcript=orig_transcript,
                                    scribe_transcript=scribe_text or None,
                                    audio_features=audio_features,
                                    model=args.gemini_model,
                                )
                                gemini_transcript = gem_res.human_transcript.strip() or orig_transcript
                                gemini_tone = gem_res.vocal_tone_and_prosody.strip()
                                gemini_emotion = gem_res.gemini_emotion.strip().lower()
                                if gem_res.audio_notes.strip():
                                    notes_parts.append(gem_res.audio_notes.strip())
                                print(f"  Gemini OK -> emotion={gemini_emotion} | tone={gemini_tone[:90]}", flush=True)
                            except Exception as e:
                                print(f"  WARN: Gemini audio failed ({type(e).__name__}: {e}), using Scribe/transcript fallback", file=sys.stderr, flush=True)
                                notes_parts.append("Gemini fallback")
                                gemini_transcript = scribe_text or orig_transcript

                jev_res = run_jev_classification(
                    jev_client,
                    episode=row.get("episode", ""),
                    speaker=row.get("speaker", ""),
                    transcript=gemini_transcript,
                    audio_features=audio_features,
                    vocal_tone_summary=gemini_tone,
                    audio_events=audio_events,
                    scribe_speakers=scribe_speakers,
                )
                print(
                    f"  Jev OK    -> emotion={jev_res['jev_emotion']} (conf={jev_res['jev_confidence']}, "
                    f"top2={jev_res['jev_top2']}, sarcasm={jev_res['jev_sarcasm_prob']})",
                    flush=True,
                )

                record = {
                    "segment_id": seg_id,
                    "scribe_transcript": scribe_text,
                    "scribe_speakers": scribe_speakers,
                    "audio_events": audio_events,
                    "gemini_transcript": gemini_transcript,
                    "gemini_tone_summary": gemini_tone,
                    "gemini_emotion": gemini_emotion or jev_res.get("jev_emotion", "neutral"),
                    "suggested_notes": " | ".join(notes_parts),
                    **jev_res,
                }
                cache[seg_id] = record
                append_cache(cache_path, record)
                processed_now += 1
                if processed_now % 10 == 0:
                    write_review_sheet(review_csv, rows, cache, genre_info["genre"])
                    print(f"  [Checkpoint] Saved {len(cache)}/{len(rows)} segments to {review_csv}", flush=True)
            except Exception as e:
                print(f"  ERROR on segment {seg_id}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
                failed_segments.append(seg_id)
            if args.delay > 0:
                time.sleep(args.delay)

    write_review_sheet(review_csv, rows, cache, genre_info["genre"])
    print(f"\nDone! Wrote review sheet to: {review_csv} ({len(cache)}/{len(rows)} segments total)", flush=True)
    if failed_segments:
        print(f"Failed segments ({len(failed_segments)}): {failed_segments}", file=sys.stderr, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
