import time
from datetime import datetime, timedelta
import re
from core.logger import get_logger
from core.db import db

logger = get_logger("antigravity.skill_alarm")

def parse_time_duration(time_str: str) -> datetime:
    """
    Parses strings like '10 seconds', '5 minutes', '1 hour', or '08:00'
    and returns a trigger datetime object.
    """
    now = datetime.now()
    time_str = time_str.lower().strip()
    
    # Check relative time: e.g., '10 seconds'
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
            
    # Check absolute time: e.g., '08:00' or '8:00 pm'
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
            # If time has passed today, schedule for tomorrow
            target += timedelta(days=1)
        return target
        
    # Fallback default: 60 seconds
    return now + timedelta(seconds=60)

def handle(entities: dict, sio_client=None) -> dict:
    time_input = entities.get("time", "10 seconds")
    label = entities.get("label", "Antigravity Timer")
    repeat = entities.get("repeat", "once")

    logger.info(f"Alarm skill activated: time={time_input}, label={label}, repeat={repeat}")

    trigger_time = parse_time_duration(time_input)
    trigger_time_str = trigger_time.isoformat()

    # Store in SQLite
    alarm_id = db.add_alarm(trigger_time_str, label, repeat)

    if sio_client:
        sio_client.emit("core_status", {
            "event": "alarm_set",
            "skill": "alarm",
            "message": f"Alarm '{label}' set for {trigger_time.strftime('%H:%M:%S')}",
            "data": {
                "id": alarm_id,
                "label": label,
                "trigger_time": trigger_time_str,
                "relative_input": time_input
            }
        })

    return {
        "status": "completed",
        "message": f"I have set an alarm for {time_input} from now."
    }
