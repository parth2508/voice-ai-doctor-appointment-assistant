# Voice AI Doctor Appointment Assistant

A voice-based doctor appointment assistant built using Python, Pipecat, ElevenLabs and Google Gemini.

The assistant, Mira, can talk to callers, check doctor availability, book appointments and cancel existing appointments. The project also includes a dashboard where users can start calls and view doctors, available slots and appointments.

## Features

- Voice conversations with Mira.
- Doctor availability checking.
- Appointment booking and cancellation.
- Phone number confirmation before booking or cancelling.
- Live conversation transcript.
- Dashboard showing doctors, slots and appointments.

## Tech Stack

- **Python / Pipecat** – Voice pipeline
- **ElevenLabs** – Speech-to-text and text-to-speech
- **Google Gemini** – Understanding requests and calling appointment tools
- **FastAPI** – Backend
- **WebRTC** – Real-time audio communication
- **HTML, CSS and JavaScript** – Frontend dashboard
- **Silero VAD** – Voice activity detection

## Run Locally

**1. Clone the repository**

```bash
git clone YOUR_REPOSITORY_URL
cd voice-ai-doctor-appointment-assistant
```

**2. Create a virtual environment**

```bash
python -m venv backend/.venv
```

Activate it on Windows:

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

**3. Install dependencies**

```bash
pip install -r backend/requirements.txt
```

**4. Set up API keys**

Create a `.env` file in the project root using `.env.example` as a template.

Add your credentials:

```env
ELEVENLABS_API_KEY=your_elevenlabs_api_key
GEMINI_API_KEY=your_gemini_api_key
ELEVENLABS_VOICE_ID=your_voice_id
```

**5. Start the application**

```bash
python backend/server.py
```

Open http://localhost:7860 in your browser.

## Tests

Run the existing unit tests:

```bash
cd backend
python -m unittest
```

## Data Storage

Doctors, available slots and appointments are stored in memory. The data resets when the server is restarted.
