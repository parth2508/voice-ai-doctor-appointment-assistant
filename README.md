# Elm Street Clinic: voice appointment assistant

A caller talks to "Mira", an AI agent that checks a doctor's availability, books and cancels appointments. The caller is identified only by the phone number they say out loud.

**LLM:** Google Gemini (`gemini-2.5-flash`, free quota). **STT and TTS:** ElevenLabs. **Framework:** Pipecat 1.17. **VAD:** Silero.

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env        # then add your two keys
python backend/server.py
```

Open http://localhost:7860 in Chrome and press **Try call**.

## How it works

```
mic -> WebRTC -> Silero VAD -> ElevenLabs STT -> Gemini + tools -> ElevenLabs TTS -> WebRTC -> speaker
```

- `backend/bot.py`: the Pipecat pipeline, system prompt, and the three tools.
- `backend/clinic.py`: in-memory doctors, slots, appointments, and the rules (valid phone, one appointment per number).
- `backend/server.py`: FastAPI. WebRTC offer endpoint, REST for the dashboard, and a server-sent-events stream.
- `frontend/index.html`: the dashboard. No build step.

Tools: `check_doctor_availability`, `book_appointment`, `cancel_appointment`.
The read-back rule is enforced in code: booking and cancelling fail unless the model passes `phone_confirmed=true`, which the prompt allows only after the caller says yes.

Data is in memory, so it resets when the server restarts.

## Pipeline description (rewrite in your own words before submitting)

Browser audio goes over WebRTC into a Pipecat pipeline. Silero VAD detects when the caller stops speaking, ElevenLabs turns the speech into text, and Gemini decides what to say or which tool to call. The three tools read and change a small in-memory clinic database. The reply goes to ElevenLabs TTS and back to the caller. Transcripts and booking changes are pushed to the dashboard through an event stream, so the appointment list updates live.
