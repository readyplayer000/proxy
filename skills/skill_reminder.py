import time
from datetime import datetime, timedelta
import re
from core.logger import get_logger
from core.db import db

logger = get_logger("antigravity.skill_reminder")

def parse_time_duration(time_str: str) -> datetime:
    now = datetime.now()
    time_str = time_str.lower().strip()
    
    # Relative time match (e.g. 5 minutes)
    match_rel = re.match(r"(\d+)\s*(second|sec|minute|min|hour|hr)s?", time_str)
    if match_rel:
        amount = int(match_rel.group(1))
        unit = match_rel.group(2)
        if "sec" in unit:
            return now + timedelta(seconds=amount)
        elif "min" in unit:
            return now + timedelta(minutes=amount)
        elif "hour" in unit or "hr" in unit:
            return now + timedelta(hours=amount)

    # Absolute time match (e.g. 10:00 am)
    match_abs = re.match(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", time_str)
    if match_abs:
        hours = int(match_abs.group(1))
        minutes = int(match_abs.group(2)) if match_abs.group(2) else 0
        ampm = match_abs.group(3)
        
        if ampm == "pm" and hours < 12:
            hours += 12
        elif ampm == "am" and hours == 12:
            hours = 0
            
        target = now.replace(hour=hours, minute=minutes, second=0, microsecond=0)
        if target < now:
            target += timedelta(days=1)
        return target
        
    return now + timedelta(minutes=5)

def handle(entities: dict, sio_client=None) -> dict:
    message = entities.get("message", "Check antigravity levitation balance")
    time_input = entities.get("time", "5 minutes")

    logger.info(f"Reminder skill activated: message={message}, time={time_input}")

    trigger_time = parse_time_duration(time_input)
    trigger_time_str = trigger_time.isoformat()

    # Save to database
    reminder_id = db.add_reminder(trigger_time_str, message)

    if sio_client:
        sio_client.emit("core_status", {
            "event": "reminder_set",
            "skill": "reminder",
            "message": f"Reminder set: '{message}' in {time_input}",
            "data": {
                "id": reminder_id,
                "message": message,
                "trigger_time": trigger_time_str,
                "relative_input": time_input
            }
        })

    return {
        "status": "completed",
        "message": f"I've set a reminder to {message} in {time_input}."
    }
