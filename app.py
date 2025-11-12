import os
import uuid
import json
import time
import base64
import threading
import queue
import signal
import sys
from datetime import datetime
from dotenv import load_dotenv
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from azure.communication.callautomation import (
    CallAutomationClient,
    MediaStreamingOptions,
    StreamingTransportType,
    MediaStreamingContentType,
    MediaStreamingAudioChannelType,
    AudioFormat
)
from services.voice_live_connection import VoiceLiveConnection
from services.azure_voice_live import AzureVoiceLive
from logger import logger  # your existing logger

# ---------------- FastAPI app and CORS ----------------
app = FastAPI()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Templates for index.html
templates = Jinja2Templates(directory="templates")

# ---------------- Global variables ----------------
stop_event = threading.Event()
connection_queue = queue.Queue()
acs_client = None
active_calls = {}
voice_client = None
voice_connection = None
acs_ws_clients = {}
lock = threading.Lock()

# ---------------- Voice client initialization ----------------
def initialize_voice_client():
    global voice_client, voice_connection

    endpoint = os.environ.get("AZURE_VOICELIVE_ENDPOINT") or "<https://your-endpoint.azure.com/>"
    agent_id = os.environ.get("AI_FOUNDRY_AGENT_ID") or "<your-agent-id>"
    project_name = os.environ.get("AI_FOUNDRY_PROJECT_NAME") or "<your-project-name>"
    api_version = os.environ.get("AZURE_VOICELIVE_API_VERSION") or "2025-10-01"
    api_key = os.environ.get("AZURE_VOICELIVE_API_KEY") or "<your-api-key>"

    from azure.identity import ClientSecretCredential
    AZURE_CLIENT_ID = os.getenv("AZURE_CLIENT_ID")
    AZURE_CLIENT_SECRET = os.getenv("AZURE_CLIENT_SECRET")
    AZURE_TENANT_ID = os.getenv("AZURE_TENANT_ID")
    region = os.getenv("AZURE_REGION")

    credential = ClientSecretCredential(
        client_id=AZURE_CLIENT_ID,
        client_secret=AZURE_CLIENT_SECRET,
        tenant_id=AZURE_TENANT_ID
    )

    scopes = "https://ai.azure.com/.default"
    token = credential.get_token(scopes)

    voice_client = AzureVoiceLive(
        azure_endpoint=endpoint,
        api_version=api_version,
        token=token.token,
        api_key=api_key,
        region=region
    )

    voice_connection = voice_client.connect(
        project_name=project_name,
        agent_id=agent_id,
        agent_access_token=token.token
    )

    # Send session configuration
    session_update = {
        "type": "session.update",
        "session": {
            "turn_detection": {
                "type": "azure_semantic_vad",
                "threshold": 0.3,
                "prefix_padding_ms": 200,
                "silence_duration_ms": 200,
                "remove_filler_words": False,
                "end_of_utterance_detection": {
                    "model": "semantic_detection_v1",
                    "threshold": 0.01,
                    "timeout": 2,
                },
            },
            "input_audio_noise_reduction": {"type": "azure_deep_noise_suppression"},
            "input_audio_echo_cancellation": {"type": "server_echo_cancellation"},
            "voice": {
                "name": "en-US-AriaNeural",
                "type": "azure-standard",
                "temperature": 0.5,
                "style": "calm",
                "role": "default",
                "rate": "0%",
                "pitch": "0%",
            },
        },
        "event_id": ""
    }
    voice_connection.send(json.dumps(session_update))
    logger.info("Session created: " + json.dumps(session_update))

# ---------------- Response listener ----------------
def listen_for_responses():
    global voice_connection
    if not voice_connection:
        return

    try:
        while not stop_event.is_set():
            raw_event = voice_connection.recv()
            if raw_event is None:
                continue

            try:
                event = json.loads(raw_event)
                event_type = event.get("type")
                logger.info(f"Received event: {event_type}")
                logger.debug(f"Full event data: {raw_event}")

                if event_type == "session.created":
                    session = event.get("session")
                    logger.info(f"Session created: {session.get('id')}")
                    for ws in acs_ws_clients.values():
                        ws.send_text(json.dumps({'event': 'session_created', 'session_id': session.get('id')}))

                elif event_type == "session.updated":
                    session = event.get("session")
                    logger.info(f"Session updated: {session.get('id')}")
                    for ws in acs_ws_clients.values():
                        ws.send_text(json.dumps({'event': 'session_updated', 'session': session}))

                elif event_type == "conversation.item.input_audio_transcription.completed":
                    user_transcript = event.get("transcript", "")
                    logger.info(f"User transcript: {user_transcript}")
                    for ws in acs_ws_clients.values():
                        ws.send_text(json.dumps({'event': 'user_transcript', 'transcript': user_transcript}))

                elif event_type == "response.text.done":
                    agent_text = event.get("text", "")
                    logger.info(f"Agent text: {agent_text}")
                    for ws in acs_ws_clients.values():
                        ws.send_text(json.dumps({'event': 'agent_text', 'text': agent_text}))

                elif event_type == "response.audio.delta":
                    audio_data = event.get("delta", "")
                    if audio_data:
                        pcm_bytes = base64.b64decode(audio_data)
                        if voice_connection and hasattr(voice_connection, "audio_queue"):
                            voice_connection.audio_queue.put(pcm_bytes)
                        for ws in acs_ws_clients.values():
                            ws.send_text(json.dumps({'event': 'agent_audio', 'audio_data': audio_data}))

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON event: {e}")
                continue

    except Exception as e:
        logger.error(f"Error in response listener: {e}")

# ---------------- Utility to get ACS client ----------------
def get_acs_client():
    global acs_client
    if acs_client is None:
        acs_connection_string = os.environ.get("ACS_CONNECTION_STRING")
        acs_client = CallAutomationClient.from_connection_string(acs_connection_string)
    return acs_client

# ---------------- Voice Live for call ----------------
def start_voice_live_for_call(call_connection_id=None):
    global voice_connection
    try:
        logger.info(f"🔄 Initializing Voice Live for call {call_connection_id}")
        initialize_voice_client()
        time.sleep(2)
        if not voice_connection or not voice_connection._connected:
            raise RuntimeError("VoiceLive WebSocket connection not ready.")
        response_thread = threading.Thread(target=listen_for_responses, daemon=True)
        response_thread.start()
        logger.info(f"✅ Voice Live session started for call: {call_connection_id}")
    except Exception as e:
        logger.error(f"❌ Error starting voice live session for call: {e}")
        raise

# ---------------- Routes ----------------

# @app.get("/", response_class=HTMLResponse)
# async def index(request: Request):
#     return templates.TemplateResponse("index.html", {"request": request})

@app.post("/acs/incomingcall")
async def acs_incoming_call(request: Request):
    try:
        events = await request.json()
        if not isinstance(events, list):
            events = [events]

        for evt in events:
            event_type = evt.get("eventType", "")
            data = evt.get("data", {}) or {}

            # SubscriptionValidationEvent
            if "SubscriptionValidationEvent" in event_type:
                validation_code = data.get("validationCode")
                if validation_code:
                    return JSONResponse({"validationResponse": validation_code})
                return JSONResponse({"error": "No validation code"}, status_code=400)

            # IncomingCall
            if "IncomingCall" in event_type:
                incoming_context = data.get("incomingCallContext")
                if not incoming_context:
                    return JSONResponse({"error": "Missing incomingCallContext"}, status_code=400)

                client = get_acs_client()
                callback_url = os.environ.get("ACS_CALLBACK_URL")
                transport_url = os.environ.get("TRANSPORT_URL")

                media_streaming = None
                if transport_url:
                    media_streaming = MediaStreamingOptions(
                        transport_url=transport_url,
                        transport_type=StreamingTransportType.WEBSOCKET,
                        content_type=MediaStreamingContentType.AUDIO,
                        audio_channel_type=MediaStreamingAudioChannelType.MIXED,
                        start_media_streaming=True,
                        enable_bidirectional=True,
                        enable_dtmf_tones=True,
                        audio_format=AudioFormat.PCM24_K_MONO
                    )

                answer_response = client.answer_call(
                    incoming_call_context=incoming_context,
                    callback_url=callback_url,
                    media_streaming=media_streaming
                ) if media_streaming else client.answer_call(
                    incoming_call_context=incoming_context,
                    callback_url=callback_url
                )

                call_connection_id = answer_response.call_connection_id
                active_calls[call_connection_id] = {
                    "status": "answered",
                    "start_time": datetime.utcnow().isoformat(),
                }
                return JSONResponse({"status": "Call answered", "callConnectionId": call_connection_id})
        return JSONResponse({"status": "ignored"})
    except Exception as e:
        logger.exception(f"Error processing ACS incoming call: {e}")
        return JSONResponse({"error": str(e)}, status_code=400)

@app.post("/acs/callevents")
async def call_events(request: Request):
    events = await request.json()
    if not isinstance(events, list):
        events = [events]

    for evt in events:
        event_type = evt.get("eventType")
        data = evt.get("data", {}) or {}
        call_id = data.get("callConnectionId")
        logger.info(f"Received call event: {event_type} | callId: {call_id}")

        if event_type == "CallConnected":
            threading.Thread(target=start_voice_live_for_call, args=(call_id,), daemon=True).start()
        elif event_type == "CallDisconnected":
            stop_event.set()
            if voice_connection:
                try:
                    voice_connection.close()
                except Exception as e:
                    logger.error(f"Error closing voice connection: {e}")
            active_calls.pop(call_id, None)

    return JSONResponse({"status": "Events processed"})

@app.get("/acs/health")
async def health_check():
    return JSONResponse({"status": "healthy", "message": "API is up and running!"})

# ---------------- WebSocket endpoint ----------------
@app.websocket("/acs/acsmediastream")
async def acs_media_stream(websocket: WebSocket):
    await websocket.accept()
    client_id = str(uuid.uuid4())
    acs_ws_clients[client_id] = websocket
    logger.info(f"WebSocket connected: {client_id}")

    async def send_outbound_audio():
        while client_id in acs_ws_clients:
            try:
                with lock:
                    if voice_connection:
                        outbound_pcm = voice_connection.get_outbound_audio()
                        if outbound_pcm:
                            await websocket.send_bytes(outbound_pcm)
                time.sleep(0.02)
            except Exception as e:
                logger.error(f"Outbound audio error: {e}")
                break

    thread = threading.Thread(target=send_outbound_audio, daemon=True)
    thread.start()

    try:
        while True:
            payload = await websocket.receive_bytes()
            if voice_connection:
                b64 = base64.b64encode(payload).decode("utf-8")
                msg = {"type": "input_audio_buffer.append", "audio": b64}
                voice_connection.send(json.dumps(msg))
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {client_id}")
    finally:
        with lock:
            acs_ws_clients.pop(client_id, None)

# ---------------- Main entry point ----------------
if __name__ == "__main__":
    load_dotenv("./.env", override=True)
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000, log_level="info")
