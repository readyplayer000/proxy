import logging
import socketio

logger = logging.getLogger("antigravity.websocket")

# Create Async Socket.IO Server
sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins='*')
socket_app = socketio.ASGIApp(sio)

@sio.event
async def connect(sid, environ):
    logger.info(f"Client connected: {sid}")
    # Determine type of client from query params or headers
    query_params = environ.get("QUERY_STRING", "")
    client_type = "ui"
    if "client_type=core" in query_params:
        client_type = "core"
    
    await sio.save_session(sid, {"client_type": client_type})
    if client_type == "core":
        await sio.enter_room(sid, "core_room")
        logger.info(f"Core daemon registered: {sid}")
    else:
        await sio.enter_room(sid, "ui_room")
        logger.info(f"UI client registered: {sid}")

@sio.event
async def disconnect(sid):
    session = await sio.get_session(sid)
    client_type = session.get("client_type", "unknown") if session else "unknown"
    logger.info(f"Client disconnected: {sid} ({client_type})")

# Broadcast commands from UI to Core
@sio.on("ui_command")
async def handle_ui_command(sid, data):
    logger.info(f"Received command from UI {sid}: {data}")
    # Forward to the core daemon room
    await sio.emit("process_command", data, room="core_room")

# Forward save_setting from UI to Core
@sio.on("save_setting")
async def handle_save_setting(sid, data):
    logger.info(f"Forwarding save_setting from UI to Core: {data}")
    await sio.emit("save_setting", data, room="core_room")

# Broadcast status updates from Core to UI
@sio.on("core_status")
async def handle_core_status(sid, data):
    logger.debug(f"Received status update from Core {sid}: {data}")
    # Forward to the UI room
    await sio.emit("status_update", data, room="ui_room")

# Broadcast voice results/speech responses from Core to UI
@sio.on("speech_response")
async def handle_speech_response(sid, data):
    logger.info(f"Received speech audio/text from Core {sid}")
    await sio.emit("play_speech", data, room="ui_room")

# Forward raw speech transcription from Core daemon to UI
@sio.on("raw_speech_captured")
async def handle_raw_speech_captured(sid, data):
    logger.info(f"Received raw speech text from Core {sid}: {data}")
    await sio.emit("raw_speech_captured", data, room="ui_room")

# Forward raw speech partial transcription from Core daemon to UI
@sio.on("raw_speech_partial")
async def handle_raw_speech_partial(sid, data):
    logger.debug(f"Received raw speech partial from Core {sid}: {data}")
    await sio.emit("raw_speech_partial", data, room="ui_room")

# Forward speech chunks (streaming) from Core daemon to UI
@sio.on("speech_chunk")
async def handle_speech_chunk(sid, data):
    logger.debug(f"Received speech chunk from Core {sid}: {data}")
    await sio.emit("speech_chunk", data, room="ui_room")

# Forward mic mute state from UI to Core
@sio.on("set_mic_muted")
async def handle_set_mic_muted(sid, data):
    logger.info(f"Forwarding set_mic_muted from UI to Core: {data}")
    await sio.emit("set_mic_muted", data, room="core_room")

# Forward cancel command from UI to Core
@sio.on("cancel_command")
async def handle_cancel_command(sid, data):
    logger.info(f"Forwarding cancel_command from UI to Core: {data}")
    await sio.emit("cancel_command", data, room="core_room")

# Forward open_web_url from Core to UI
@sio.on("open_web_url")
async def handle_open_web_url(sid, data):
    logger.info(f"Received open_web_url from Core {sid}: {data}")
    await sio.emit("open_web_url", data, room="ui_room")

