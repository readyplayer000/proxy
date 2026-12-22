import os
import time
import threading
from datetime import datetime
from dotenv import load_dotenv

# Load local environment variables
load_dotenv()

import socketio
from core.logger import get_logger
from core.db import db
from core.nlu import nlu
from core.stt import stt
from core.tts import tts
from core.speaker_auth import verify_speaker, get_voice_profile
from core.toast import show_toast
from skills import execute_skill

logger = get_logger("antigravity.daemon")

sio = socketio.Client()
backend_url = os.getenv("BACKEND_URL", "http://backend:8000")

# Flag to monitor connections
connected = False

@sio.event
def connect():
    global connected
    connected = True
    logger.info("Successfully connected to Antigravity API Backend.")
    active_alarms = db.get_active_alarms()
    active_reminders = db.get_active_reminders()
    logger.info(f"Loaded {len(active_alarms)} active alarms and {len(active_reminders)} active reminders from db.")

@sio.event
def disconnect():
    global connected
    connected = False
    logger.warning("Disconnected from Antigravity API Backend.")

@sio.on("save_setting")
def on_save_setting(data):
    key = data.get("key")
    value = data.get("value")
    if key:
        db.set_setting(key, str(value))
        logger.info(f"Setting saved from client: {key}={value}")

@sio.on("set_mic_muted")
def on_set_mic_muted(data):
    muted = data.get("muted", False)
    stt.set_muted(muted)
    logger.info(f"Microphone mute state set by UI client: muted={muted}")

@sio.on("cancel_command")
def on_cancel_command(data):
    cmd_id = data.get("id")
    logger.info(f"Cancel command request received from UI for command ID: {cmd_id}")
    global is_speaking
    is_speaking = False

@sio.on("process_command")
def on_process_command(data):
    command = data.get("command", "")
    command_clean = command.strip()
    if not command_clean:
        return

    # Check for compound / multi-tasking commands (e.g., "open youtube and play perfect song", "open notepad and set volume to 50")
    if (" and " in command_clean.lower() or " then " in command_clean.lower()) and not command_clean.lower().startswith("when i say"):
        sub_cmds = re.split(r"\s+(?:and|then)\s+", command_clean, flags=re.IGNORECASE)
        if len(sub_cmds) > 1 and all(len(c.strip()) > 2 for c in sub_cmds):
            logger.info(f"Multi-tasking compound command detected: {sub_cmds}. Executing sequential steps...")
            for sub_cmd in sub_cmds:
                sub_clean = sub_cmd.strip()
                if sub_clean:
                    on_process_command({"command": sub_clean})
                    time.sleep(0.5)
            return

    logger.info(f"Command received: '{command_clean}'")
    
    # Notify UI
    if connected:
        sio.emit("core_status", {
            "event": "started",
            "skill": "core",
            "message": f"Processing: '{command_clean}'...",
            "data": {"command": command_clean}
        })
    
    # 1. NLU Intent classification and slot extraction
    nlu_result = nlu.process(command_clean)
    intent = nlu_result["intent"]
    entities = nlu_result["entities"]
    
    logger.info(f"Resolved Intent: {intent} | Entities: {entities}")
    
    # Add special entities for search and ml_query
    if intent == "search" and "query" not in entities:
        entities["query"] = command_clean
    if intent == "ml_query" and "query" not in entities:
        entities["query"] = command_clean

    # Log to SQLite history
    db.log_command(command, intent, "processing")
    
    # 2. Execute Skill / Agent Workflow
    try:
        local_resp = entities.get("response", "")
        # If NLU resolved a specific local response (time, date, greeting, joke), speak it immediately with 0 latency
        if local_resp and not local_resp.startswith("Operating in local offline"):
            status = "completed"
            response_text = local_resp
            db.log_command(command, intent, status)
        elif intent in ["gemini_query", "ml_query"]:
            from core.workflow_engine import WorkflowEngine
            import asyncio
            
            # Emit starting workflow state
            if connected:
                sio.emit("core_status", {
                    "event": "workflow_started",
                    "skill": "core",
                    "message": "Initiating Agent State Workflow...",
                    "data": {"command": command}
                })
            
            loop = asyncio.new_event_loop()
            response_text = loop.run_until_complete(WorkflowEngine().run(command, sio if connected else None))
            loop.close()
            
            status = "completed"
            db.log_command(command, intent, status)
        else:
            result = execute_skill(intent, entities, sio if connected else None)
            status = result.get("status", "completed")
            response_text = result.get("message", "Action completed.")
            db.log_command(command, intent, status)
    except Exception as e:
        logger.exception(f"Error executing skill or workflow: {e}")
        status = "error"
        response_text = f"Sorry, I encountered an internal error: {str(e)}"
        db.log_command(command, intent, status)

    # 3. Generate TTS Voice Feedback & Lock Mic to prevent feedback loop
    acquire_speak_lock(response_text)
    base64_audio, fallback_browser = tts.generate_speech_audio(response_text)
    
    # Native SAPI5 Windows Voice Output if running locally
    tts.speak_local(response_text)
    
    # 4. Broadcast execution completion & speech response to UI
    if connected:
        sio.emit("core_status", {
            "event": "completed",
            "skill": intent,
            "message": response_text,
            "data": {
                "status": status,
                "response": response_text,
                "command": command
            }
        })
        
        sio.emit("speech_response", {
            "text": response_text,
            "audio": base64_audio,
            "fallback": fallback_browser
        })

import re

last_activity_time = 0.0
CONVERSATION_TIMEOUT = 30.0
is_speaking = False

def clear_speaking_flag(delay):
    global is_speaking
    time.sleep(delay)
    is_speaking = False
    logger.info("Speaking lock cleared. Microphone listening active.")

def acquire_speak_lock(text):
    global is_speaking
    is_speaking = True
    words = len(text.split())
    duration = max(2.0, words / 2.5 + 2.0)
    logger.info(f"Microphone muted: Acquiring speak lock for {duration:.1f}s (response text: '{text[:20]}...')")
    threading.Thread(target=clear_speaking_flag, args=(duration,), daemon=True).start()

def process_speech_command(cmd_text: str, captured_audio):
    # Re-enable wake word lock immediately after processing command to prevent speaker echo loops
    global last_activity_time
    last_activity_time = 0.0
    # Check speaker verification
    profile = get_voice_profile()
    if profile is not None:
        verified = verify_speaker(captured_audio)
        if not verified:
            logger.warning("Biometric speaker verification FAILED. Command rejected.")
            show_toast("Security Warning", "Unauthorized voice rejected.")
            return
        logger.info("Biometric speaker verification SUCCESS.")
    else:
        logger.warning("No voice profile enrolled or lock disabled. Security check bypassed.")
        
    # Trigger execution
    on_process_command({"command": cmd_text})

def on_speech_partial(phrase: str):
    """
    Callback triggered when the STT module captures a partial (interim) transcript from the microphone.
    Emits raw_speech_partial to backend/UI.
    """
    global is_speaking
    if is_speaking:
        return
    if connected:
        try:
            sio.emit("raw_speech_partial", {"text": phrase})
        except Exception as e:
            logger.warning(f"Failed to emit raw speech partial: {e}")

def on_speech_finalized(phrase: str, captured_audio):
    """
    Callback triggered when the STT module finalizes a spoken phrase from the microphone.
    Offloads to background thread to avoid blocking the audio stream.
    """
    global is_speaking
    if is_speaking:
        logger.info(f"Ignoring captured speech because assistant is speaking (lock active): '{phrase}'")
        return
        
    logger.info(f"Finalized speech detected. Offloading to background thread: '{phrase}'")
    threading.Thread(
        target=process_finalized_speech_async,
        args=(phrase, captured_audio),
        daemon=True
    ).start()

def process_finalized_speech_async(phrase: str, captured_audio):
    """
    Performs wake-word detection, speaker verification, LLM transcript correction,
    UI notification, and command routing asynchronously in the background.
    """
    global last_activity_time
    phrase_lower = phrase.lower().strip()
    
    # Filter out Vosk acoustic noise, unknown phonetic tokens, and empty phrases
    if not phrase_lower or phrase_lower in ["[unk]", "unk", "the", "a", "uh", "um"] or len(phrase_lower) < 2:
        logger.info(f"Ignoring acoustic noise / unknown speech token: '{phrase}'")
        return

    logger.info(f"Async processing finalized speech: '{phrase}'")
    
    wake_word = os.getenv("APEX_WAKE_WORD", "proxy").lower()
    
    # Define phonetic/common variations of the wake-word "proxy" to ensure robust voice wakeup
    wake_variants = [
        "hey " + wake_word, "hi " + wake_word, wake_word,
        "hey roxy", "hi roxy", "roxy",
        "hey proxi", "hi proxi", "proxi",
        "hey broxi", "hi broxi", "broxi",
        "hey boxy", "hi boxy", "boxy",
        "hey toxic", "hi toxic", "toxic",
        "hey rocks he", "rocks he"
    ]
    # Sort variants by length descending so longer matches split first
    wake_variants.sort(key=len, reverse=True)
    
    matched_wake = None
    for variant in wake_variants:
        if variant in phrase_lower:
            matched_wake = variant
            break
            
    now = time.time()
    in_conversation = (now - last_activity_time) < CONVERSATION_TIMEOUT
    
    if matched_wake:
        # Extract command after the matched wake word variation
        cmd_text = phrase_lower.split(matched_wake)[-1].strip()
        cmd_text = re.sub(r"^[,\.\?\!\s\-]+", "", cmd_text) # Clean leading punctuation/spaces
        if cmd_text in ["[unk]", "unk", "the", "a", "uh", "um"]:
            cmd_text = ""
        
        last_activity_time = now # Start/Reset the conversation window
        
        if not cmd_text:
            logger.info(f"Wake word '{matched_wake}' detected, entering 30s conversation mode. Responding...")
            show_toast(f"{wake_word.title()} Active", "Continuous listening active for 30 seconds.")
            if connected:
                sio.emit("core_status", {
                    "event": "conversation_mode_active",
                    "skill": "core",
                    "message": "Continuous listening active for 30 seconds...",
                    "data": {"timeout": CONVERSATION_TIMEOUT}
                })
            acquire_speak_lock("Yes?")
            tts.speak_local("Yes?")
            return
            
        logger.info(f"Wake word '{matched_wake}' detected! Command payload: '{cmd_text}'. Processing...")
        
    elif in_conversation:
        cmd_text = phrase_lower
        
        # User wishes to exit conversation mode early
        if cmd_text in ["stop", "exit", "goodbye", "cancel", "stop listening", "go to sleep"]:
            logger.info("Exit conversation command received. Closing 30s window.")
            last_activity_time = 0.0
            show_toast("Proxy Sleeping", "Goodbye! Wake word lock re-enabled.")
            if connected:
                sio.emit("core_status", {
                    "event": "conversation_mode_inactive",
                    "skill": "core",
                    "message": "Wake word lock re-enabled."
                })
            acquire_speak_lock("Goodbye")
            tts.speak_local("Goodbye")
            return
            
        last_activity_time = now # Reset timer on each follow-up command!
        logger.info(f"Continuous conversation active! Processing follow-up command: '{cmd_text}'")
    else:
        # Bypassed - does not match wake word and not in active conversation window
        logger.info(f"Ignoring background speech (no wake word matched): '{phrase_lower}'")
        return

    # Biometric Speaker Verification (if profile exists)
    profile = get_voice_profile()
    if profile is not None:
        verified = verify_speaker(captured_audio)
        if not verified:
            logger.warning("Biometric speaker verification FAILED. Command rejected.")
            show_toast("Security Warning", "Unauthorized voice rejected.")
            return
        logger.info("Biometric speaker verification SUCCESS.")
    else:
        logger.warning("No voice profile enrolled or lock disabled. Security check bypassed.")

    # Apply LLM correction layer on cmd_text
    from core.gemini_client import correct_sentence
    corrected_cmd = correct_sentence(cmd_text)
    is_corrected = corrected_cmd.lower().strip() != cmd_text.lower().strip()

    # Emit raw_speech_captured with the final corrected text
    if connected:
        try:
            sio.emit("raw_speech_captured", {
                "text": corrected_cmd,
                "raw_text": cmd_text,
                "is_corrected": is_corrected
            })
        except Exception as e:
            logger.warning(f"Failed to emit raw speech: {e}")

    # Trigger execution of corrected command
    on_process_command({"command": corrected_cmd})

def check_alarms_and_reminders_loop():
    """
    Background thread that polls active alarms/reminders every second.
    """
    while True:
        try:
            now_dt = datetime.now()

            # Poll active alarms
            active_alarms = db.get_active_alarms()
            for alarm in active_alarms:
                trigger_time = datetime.fromisoformat(alarm["time"])
                if now_dt >= trigger_time:
                    alarm_msg = f"Attention: Your alarm {alarm['label']} is ringing."
                    logger.info(f"ALARM TRIGGERED: id={alarm['id']}, label='{alarm['label']}'")
                    
                    show_toast("Alarm Ringing", alarm_msg)
                    tts.speak_local(alarm_msg)
                    
                    if connected:
                        sio.emit("core_status", {
                            "event": "alarm_triggered",
                            "skill": "alarm",
                            "message": f"Alarm triggered: {alarm['label']}",
                            "data": {
                                "id": alarm["id"],
                                "label": alarm["label"]
                            }
                        })
                        base64_audio, fallback_browser = tts.generate_speech_audio(alarm_msg)
                        sio.emit("speech_response", {
                            "text": alarm_msg,
                            "audio": base64_audio,
                            "fallback": fallback_browser
                        })
                    
                    db.deactivate_alarm(alarm["id"])

            # Poll active reminders
            active_reminders = db.get_active_reminders()
            for reminder in active_reminders:
                trigger_time = datetime.fromisoformat(reminder["time"])
                if now_dt >= trigger_time:
                    reminder_msg = f"Reminder: {reminder['message']}."
                    logger.info(f"REMINDER TRIGGERED: id={reminder['id']}, message='{reminder['message']}'")
                    
                    show_toast("Reminder Alerts", reminder_msg)
                    tts.speak_local(reminder_msg)
                    
                    if connected:
                        sio.emit("core_status", {
                            "event": "reminder_triggered",
                            "skill": "reminder",
                            "message": f"Reminder: {reminder['message']}",
                            "data": {
                                "id": reminder["id"],
                                "message": reminder["message"]
                            }
                        })
                        base64_audio, fallback_browser = tts.generate_speech_audio(reminder_msg)
                        sio.emit("speech_response", {
                            "text": reminder_msg,
                            "audio": base64_audio,
                            "fallback": fallback_browser
                        })
                    
                    db.deactivate_reminder(reminder["id"])

        except Exception as e:
            logger.error(f"Error checking alarms/reminders: {e}")
            
        time.sleep(1.0)

def socket_connect_loop():
    """
    Background socket connection loop.
    """
    global connected
    while True:
        if not connected:
            try:
                url_with_params = f"{backend_url}?client_type=core"
                logger.info(f"Connecting to backend WebSocket server at: {url_with_params}")
                sio.connect(url_with_params, wait_timeout=10)
                sio.wait()
            except Exception as e:
                logger.error(f"Failed to connect to backend: {e}. Retrying in 5 seconds...")
                time.sleep(5)
        else:
            time.sleep(1)

def main():
    # Start Socket.IO in a separate thread
    socket_thread = threading.Thread(target=socket_connect_loop, daemon=True)
    socket_thread.start()

    # Start alarm checks in separate thread
    monitor_thread = threading.Thread(target=check_alarms_and_reminders_loop, daemon=True)
    monitor_thread.start()
    
    # Check if we should initialize sounddevice mic input
    use_mock = os.getenv("USE_MOCK_SERVICES", "false").lower() == "true"
    
    if not use_mock:
        try:
            # Main thread runs the continuous microphone capture loop
            stt.listen_microphone_loop(on_speech_finalized, on_speech_partial)
        except Exception as me:
            logger.critical(f"Mic stream failed: {me}. Daemon falling back to passive network listen mode.")
            while True:
                time.sleep(1)
    else:
        logger.info("Mock mode active. Core daemon running in passive socket listener mode (Microphone disabled).")
        while True:
            time.sleep(1)

if __name__ == "__main__":
    main()
