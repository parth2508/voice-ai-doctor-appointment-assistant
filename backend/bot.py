"""The Pipecat voice pipeline.

caller audio -> ElevenLabs STT -> Gemini (with tools) -> ElevenLabs TTS -> caller audio
Silero VAD decides when the caller starts and stops speaking.
"""
import datetime as dt
import os

from loguru import logger
from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import (
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMRunFrame,
    LLMTextFrame,
    TranscriptionFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.services.elevenlabs.stt import ElevenLabsRealtimeSTTService
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
from pipecat.services.google.llm import GoogleLLMService
from pipecat.services.llm_service import FunctionCallParams
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from clinic import clinic
from events import bus

SYSTEM_PROMPT = """You are Mira, the phone assistant at Elm Street Clinic. You help callers check a doctor's availability, book an appointment, or cancel one. Today is {today}.

This is a live phone call, so:
- Speak in short, natural sentences. No lists, no markdown, no emojis.
- Say times the way people do: "ten thirty in the morning", "two pm".
- When you give the times for a day, say every time the tool returned for that day, in order, grouped by morning and afternoon, for example "in the morning I have nine thirty, ten and eleven thirty, and in the afternoon three and four". Never skip a returned time.
- If the tool returns several days, name the days first (at most three) and let the caller pick one, then give every time for that day. If more_dates is true, offer to look at later days.
- Only offer slots that came from the check_doctor_availability tool. Never invent a slot.
- Convert "tomorrow", "next Monday" and similar into a YYYY-MM-DD date yourself before calling a tool.

Identifying the caller:
- You know the caller only by the phone number they say out loud.
- Before you book or cancel, ask for their 10-digit phone number, then read it back digit by digit in groups (for example "nine eight seven, six five four, three two one zero") and ask "is that right?".
- Call book_appointment or cancel_appointment only after the caller says yes, and then pass phone_confirmed=true.
- If the caller corrects the number, read the corrected number back again.

Booking: find out the doctor or speciality, check availability, let the caller pick, get and confirm the phone number, book, then say the doctor, day and time back once.
Cancelling: get and confirm the phone number, cancel, tell the caller it is done.
If a tool returns an error, explain it simply and help the caller fix it. If the caller asks for something else, politely say you can only help with appointments."""

TOOLS = ToolsSchema(standard_tools=[
    FunctionSchema(
        name="check_doctor_availability",
        description="List free appointment slots. Filter by doctor name, speciality and/or date.",
        properties={
            "doctor_name": {"type": "string", "description": "Doctor's name or surname, e.g. 'Rao'."},
            "speciality": {"type": "string", "description": "e.g. 'cardiologist', 'dermatologist'."},
            "date": {"type": "string", "description": "YYYY-MM-DD. Leave out to see the next openings."},
        },
        required=[],
    ),
    FunctionSchema(
        name="book_appointment",
        description="Book a free slot for the caller. Only call after the caller confirmed their phone number.",
        properties={
            "doctor_name": {"type": "string"},
            "date": {"type": "string", "description": "YYYY-MM-DD"},
            "time": {"type": "string", "description": "24-hour HH:MM, exactly as returned by availability."},
            "phone_number": {"type": "string", "description": "The caller's 10 digits, digits only."},
            "phone_confirmed": {"type": "boolean", "description": "True only if you read the number back and the caller said yes."},
            "patient_name": {"type": "string", "description": "Optional."},
        },
        required=["doctor_name", "date", "time", "phone_number", "phone_confirmed"],
    ),
    FunctionSchema(
        name="cancel_appointment",
        description="Cancel the caller's appointment, found by phone number. Only call after the caller confirmed it.",
        properties={
            "phone_number": {"type": "string", "description": "The caller's 10 digits, digits only."},
            "phone_confirmed": {"type": "boolean", "description": "True only if you read the number back and the caller said yes."},
        },
        required=["phone_number", "phone_confirmed"],
    ),
])


class TranscriptTap(FrameProcessor):
    """Passes every frame through and copies text to the dashboard."""

    def __init__(self, role: str):
        super().__init__()
        self.role = role
        self._buf: list[str] = []

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if self.role == "user" and isinstance(frame, TranscriptionFrame) and frame.text.strip():
            bus.publish({"type": "transcript", "role": "user", "text": frame.text.strip()})
        elif self.role == "assistant":
            if isinstance(frame, LLMFullResponseStartFrame):
                self._buf = []
            elif isinstance(frame, LLMTextFrame):
                self._buf.append(frame.text)
            elif isinstance(frame, LLMFullResponseEndFrame):
                text = "".join(self._buf).strip()
                self._buf = []
                if text:
                    bus.publish({"type": "transcript", "role": "assistant", "text": text})
        await self.push_frame(frame, direction)


# ---------- tool handlers ----------
async def h_check(params: FunctionCallParams):
    a = params.arguments
    bus.publish({"type": "tool", "text": "Checking availability"})
    result = clinic.check_availability(a.get("doctor_name"), a.get("speciality"), a.get("date"))
    await params.result_callback(result)


async def h_book(params: FunctionCallParams):
    a = params.arguments
    bus.publish({"type": "tool", "text": "Booking"})
    result = clinic.book(
        a.get("doctor_name"), a.get("date"), a.get("time"),
        a.get("phone_number"), bool(a.get("phone_confirmed")), a.get("patient_name"),
    )
    if result["ok"]:
        bus.publish({"type": "booked", "appointment": result["appointment"]})
    await params.result_callback(result)


async def h_cancel(params: FunctionCallParams):
    a = params.arguments
    bus.publish({"type": "tool", "text": "Cancelling"})
    result = clinic.cancel(a.get("phone_number"), bool(a.get("phone_confirmed")))
    if result["ok"]:
        bus.publish({"type": "cancelled", "appointment": result["cancelled"]})
    await params.result_callback(result)


async def run_bot(connection):
    transport = SmallWebRTCTransport(
        webrtc_connection=connection,
        params=TransportParams(audio_in_enabled=True, audio_out_enabled=True),
    )

    stt = ElevenLabsRealtimeSTTService(api_key=os.environ["ELEVENLABS_API_KEY"])
    tts = ElevenLabsTTSService(
        api_key=os.environ["ELEVENLABS_API_KEY"],
        settings=ElevenLabsTTSService.Settings(
            voice=os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM"),
            model="eleven_flash_v2_5",
        ),
    )
    llm = GoogleLLMService(
        api_key=os.environ["GEMINI_API_KEY"],
        settings=GoogleLLMService.Settings(
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            system_instruction=SYSTEM_PROMPT.format(today=dt.date.today().strftime("%A, %Y-%m-%d")),
            temperature=0.4,
        ),
    )
    llm.register_function("check_doctor_availability", h_check)
    llm.register_function("book_appointment", h_book)
    llm.register_function("cancel_appointment", h_cancel)

    context = LLMContext(
        messages=[{"role": "user", "content": "A caller just connected. Greet them in one short sentence."}],
        tools=TOOLS,
    )
    user_agg, assistant_agg = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer()),
    )

    pipeline = Pipeline([
        transport.input(),
        stt,
        TranscriptTap("user"),
        user_agg,
        llm,
        TranscriptTap("assistant"),
        tts,
        transport.output(),
        assistant_agg,
    ])
    task = PipelineTask(pipeline)

    @transport.event_handler("on_client_connected")
    async def on_connected(transport, client):
        logger.info("caller connected")
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_disconnected(transport, client):
        logger.info("caller left")
        await task.cancel()

    await PipelineRunner(handle_sigint=False).run(task)