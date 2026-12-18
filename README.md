# 🩺 MedScribe: AI Medical Scribe (Student Project)

[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit)](https://streamlit.io/)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python)](https://www.python.org/)

> A student-built demo that transcribes a consultation locally, extracts clinical entities with an LLM, and drafts structured reports for clinician review.

Built for the **Create AI Agents Championship** (Dubai Chamber of Digital Economy).

> ⚠️ **Demo only — not for clinical use.** Use synthetic or consented test audio only. Every generated note must be reviewed and corrected by a clinician before any real-world use.

---

## What it does

- 🎙️ **Local transcription** — Audio is transcribed on your machine with [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper) (base model, English). The audio file itself is not uploaded.
- 🔍 **Click-to-source verification** — Each transcript segment has a Play button that jumps the audio player to that exact moment, so a reviewer can check any line against the recording.
- 🧠 **LLM entity extraction** — The transcript is sent to the [Groq API](https://groq.com/) (`openai/gpt-oss-120b`) to extract symptoms, duration, vitals, and suggested ICD-10 codes. **This step is cloud-based: transcript text leaves your machine.** Suggested codes are unvalidated LLM output and must be checked.
- 📄 **Draft reports** — SOAP note, prior-authorization letter, and patient summary are drafted from the extracted entities for clinician editing.
- 🏥 **FHIR-shaped JSON export** — Downloads a demo JSON file shaped like HL7 FHIR resources. It is **not validated** against the FHIR specification and is not connected to any EHR (Epic, Cerner, Malaffi, or other).

## How it works

```
[Audio upload / demo case]
        │
        ▼
[Faster-Whisper — local] ──► transcript with timestamps
        │
        ▼
[Groq API — cloud] ──► entity extraction (symptoms, vitals, suggested ICD-10)
        │
        ▼
[Entity graph (dict)] ──► draft SOAP / prior-auth / patient summary (Groq API)
        │
        ▼
[Review UI] ──► click-to-source playback, editable drafts, FHIR-shaped JSON download
```

## Demo data

`test_cases/` contains 5 synthetic consultations generated with text-to-speech (see `generate_test_cases.py`). They prove the pipeline runs end to end; they are clean English TTS, so they do not measure real-world accuracy.

## Setup

1. Clone the repo and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   Note: `torch`, `torchaudio`, and `pyannote.audio` are listed for planned speaker diarization but are not used by the current app; you can skip them to install faster.
2. Create a `.env` file with your Groq API key:
   ```
   GROQ_API_KEY=your_key_here
   ```
3. Run the app:
   ```bash
   streamlit run app.py
   ```

## Known limitations (honest list)

- **Privacy:** Audio stays local; transcript text is sent to Groq's cloud for extraction and report drafting. Do not use real patient data.
- **Accuracy is unmeasured.** No evaluation against ground truth has been done yet, so no accuracy or time-saving numbers are claimed.
- **English only** (`language="en"`), Whisper base model — expect errors on accents, noise, drug names, and doses.
- **No speaker diarization** yet; all segments are labelled `[Speaker]`.
- Reports are drafted from extracted entities, not the full transcript, so details like allergies, medications, and negations can be missed. Clinician review is essential.
- ICD-10 suggestions are not validated against an official code list. CPT coding is not implemented.
- PDF export code exists but is not wired to a download button yet.
- Single-user demo: audio is written to a fixed `temp_audio.wav` file; not suitable for concurrent users.

## Roadmap

- [ ] Evaluation harness: WER, entity precision/recall, and a published failure table on synthetic cases
- [ ] Urdu–English code-switched consultations (OPD setting in Pakistan) with a Roman Urdu patient summary
- [ ] Schema-validated extraction and clinician sign-off before export
- [ ] Speaker diarization
- [ ] Per-session temp files with delete-after-use

## License

No license file yet — all rights reserved by the author for now.
