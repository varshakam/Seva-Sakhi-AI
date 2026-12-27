# SevaSakhi AI

SevaSakhi AI is a multilingual, voice-first single-page demonstration assistant for Indian postal services. It supports Kannada, Hindi and English.

## Features

- Browser speech recognition and hybrid speech synthesis: Google Cloud Kannada (`kn-IN`) plus existing browser Hindi and English voices
- Shared Listen, Pause, Resume and Stop controls, including sequential playback for long Kannada instructions
- Long-instruction playback, missing-voice feedback and optional automatic reading of important instructions
- Editable transcripts and written text input
- Five coordinated modular agents and a central orchestrator
- Postal savings scheme information
- Eligibility guidance
- Document checklists
- Scheme-specific, multilingual next-step guidance with document readiness, voice playback, follow-up questions and session resume
- Multilingual beneficiary consent and protection guidance with clear limits on what the assistant can verify or authorize
- SQLite interaction and agent execution records
- Responsive, accessible Indian-inspired interface

## Technology

- React 19, Vite and TypeScript
- FastAPI and Python
- SQLite
- Browser Web Speech APIs

## Run

### Backend

```powershell
cd D:\SevaSakhi-AI\backend
python -m pip install -r requirements.txt
# Authenticate with Application Default Credentials, or set GOOGLE_APPLICATION_CREDENTIALS
# to a service-account JSON file kept outside this repository.
gcloud auth application-default login
$env:GOOGLE_TTS_KN_VOICE = "kn-IN-Wavenet-A"
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8001
```

Enable the Google Cloud Text-to-Speech API for the authenticated project. The backend reads credentials through Google Application Default Credentials; React never receives them. `GOOGLE_TTS_KN_VOICE` is optional and defaults to the female `kn-IN-Wavenet-A` voice. Only Kannada (`kn-IN-`) voices are accepted.

### Frontend

```powershell
cd D:\SevaSakhi-AI
npm.cmd run dev
```

Open the Vite URL shown in the terminal.

## API

- `GET /api/health`
- `POST /api/speech/kannada` — returns sequential base64-encoded MP3 chunks for Kannada playback; audio is cached in memory per session for up to 15 minutes
- `GET /api/schemes?language=kn|hi|en`
- `GET /api/schemes/{scheme_id}?language=kn|hi|en`
- `POST /api/query`
- `POST /api/eligibility`
- `POST /api/documents`
- `POST /api/workflow/state`
- `POST /api/guidance`
- `POST /api/guidance/progress`
- `POST /api/guidance/question`
- `GET /api/sessions/{session_id}/workflow`
- `GET /api/sessions/{session_id}/guidance?scheme_id=ssy`
- `POST /api/protection`
- `GET /api/sessions?limit=20`
- `GET /api/sessions/{session_id}`
- `GET /api/sessions/{session_id}/documents?scheme_id=ssy`

## Demo

1. Start with Kannada or switch to Hindi or English.
2. Use the microphone or type a question.
3. Try: “ನನಗೆ ಅಂಚೆ ಕಚೇರಿಯಲ್ಲಿ ಯಾವ ಉಳಿತಾಯ ಯೋಜನೆಗಳು ಲಭ್ಯವಿವೆ?”
4. Select a scheme, complete the eligibility check, and mark each checklist document as available or provided.
5. When all required documents are ready, choose “Guide Me Through the Next Steps” and move through the scheme-specific procedure one step at a time.
6. Use the Listen control or ask a follow-up question in Kannada, Hindi or English.
7. Use Beneficiary Protection for a third-party collection scenario.
8. Use the speech controls to pause, resume or stop playback. Automatic reading of important instructions can be enabled from the accessibility setting.

## Phase 7 verification

The completed demo has been verified for:

- Kannada, Hindi and English interface switching
- Scheme retrieval and source metadata
- Eligibility checks and missing-detail responses
- Document checklists and SQLite persistence
- Beneficiary protection guidance and protection-agent execution
- Session history, agent execution history and source references
- Production frontend build

The browser microphone and Hindi/English speech depend on the browser and operating system. Kannada cloud speech requires a configured Google Cloud Text-to-Speech project and backend credentials. Checklist status is user-provided and does not mean documents have been officially verified. Where current official sources do not specify forms, payments, processing steps or timelines, the guidance asks users to confirm with the post office. This demo does not access postal accounts or perform financial transactions.

## Limitations

Kannada cloud playback requires Google Cloud credentials; Hindi and English use matching browser voices. SevaSakhi does not access postal accounts, perform transactions or make official eligibility decisions. Confirm current rules with authorized India Post staff. Run backend workflow tests with `python -m unittest discover -s backend -p "test_*.py"`.

## Deployment

### Frontend (Vercel)
Set environment variable VITE_API_URL to your deployed backend URL.

### Backend (Render)
Start command: uvicorn main:app --host 0.0.0.0 --port $PORT`nSet ALLOWED_ORIGINS to your Vercel frontend URL(s), comma-separated.
SQLite database file is local-only and not committed.

