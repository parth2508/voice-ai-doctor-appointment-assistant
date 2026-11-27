# Voice AI Doctor Appointment Assistant

A voice-based doctor appointment assistant for Elm Street Clinic. Patients can talk to Mira, an AI receptionist, to check doctor availability, book appointments and cancel existing appointments.

## Features

- Voice conversations with Mira.
- Check doctor availability by speciality.
- Book and cancel appointments.
- Confirm the caller's phone number before booking or cancelling.
- Live conversation transcript.
- Dashboard showing doctors, available slots and appointments.

## Tech Stack

- **Python and Pipecat** – Voice pipeline.
- **ElevenLabs** – Speech-to-text and text-to-speech.
- **Google Gemini** – Understands requests and manages conversations.
- **FastAPI** – Backend server and APIs.
- **WebRTC** – Real-time audio communication.
- **HTML, CSS and JavaScript** – Dashboard.
- **Silero VAD** – Voice activity detection.

## How It Works

The caller speaks through the browser microphone. WebRTC sends the audio to the backend, where Pipecat manages the voice pipeline. Silero VAD detects speech activity, and ElevenLabs converts the caller's speech into text.

Gemini understands the request and can call three Python tools: `check_doctor_availability`, `book_appointment` and `cancel_appointment`. These tools use the clinic module to check availability and manage appointments.

ElevenLabs converts the assistant's response into speech, which is sent back to the browser. The dashboard receives live transcripts and appointment updates through server-sent events.

## Project Structure

```text
voice-clinic/
├── backend/
│   ├── bot.py
│   ├── server.py
│   ├── clinic.py
│   ├── events.py
│   ├── test_clinic.py
│   ├── test_prompt.py
│   └── requirements.txt
├── frontend/
│   └── index.html
├── .env.example
├── .gitignore
└── README.md
```

## Setup

1. Clone the repository:

```bash
git clone https://github.com/parth2508/voice-ai-doctor-appointment-assistant.git
cd voice-ai-doctor-appointment-assistant
```

2. Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

3. Install dependencies:

```bash
pip install -r backend/requirements.txt
```

4. Create a `.env` file in the project root using `.env.example`. Add your API credentials:

```env
ELEVENLABS_API_KEY=your_elevenlabs_api_key
GEMINI_API_KEY=your_gemini_api_key
ELEVENLABS_VOICE_ID=your_voice_id
```

5. Start the application:

```bash
python backend/server.py
```

Open http://localhost:7860 in Chrome.

## Running Tests

```bash
cd backend
python -m unittest
```

## Data Storage

Doctor details, available slots and appointments are stored in memory. The data resets when the server restarts.

**Note:** API keys are not included in this repository. Add your own credentials to the local `.env` file.
