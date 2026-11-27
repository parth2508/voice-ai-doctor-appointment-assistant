"""FastAPI app: WebRTC signalling, REST for the dashboard, an event stream, and the static frontend."""
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

import uvicorn  # noqa: E402
from fastapi import BackgroundTasks, FastAPI, Request  # noqa: E402
from fastapi.responses import StreamingResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pipecat.transports.smallwebrtc.request_handler import (  # noqa: E402
    ConnectionMode,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)

from bot import run_bot  # noqa: E402
from clinic import clinic  # noqa: E402
from events import bus  # noqa: E402

app = FastAPI()
webrtc = SmallWebRTCRequestHandler(connection_mode=ConnectionMode.SINGLE)


@app.post("/api/offer")
async def offer(request: Request, background: BackgroundTasks):
    req = SmallWebRTCRequest.from_dict(await request.json())

    async def on_connection(conn):
        background.add_task(run_bot, conn)

    return await webrtc.handle_web_request(req, on_connection)


@app.get("/api/doctors")
async def doctors():
    return clinic.board()


@app.get("/api/appointments")
async def appointments():
    return clinic.list_appointments()


@app.get("/api/events")
async def events():
    q = bus.subscribe()

    async def stream():
        try:
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {json.dumps(ev)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            bus.unsubscribe(q)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "frontend", html=True), name="web")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860)
