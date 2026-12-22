from core.logger import get_logger
from core.db import db

logger = get_logger("antigravity.skill_learn_command")

def handle(entities: dict, sio_client=None) -> dict:
    trigger = entities.get("trigger")
    action_command = entities.get("action_command")
    
    logger.info(f"Learn command skill activated: trigger='{trigger}', action='{action_command}'")
    
    if not trigger or not action_command:
        msg = "I couldn't understand the command mapping. Please say something like: 'when I say Hello do open notepad'."
        if sio_client:
            sio_client.emit("core_status", {
                "event": "learn_command_failed",
                "skill": "learn_command",
                "message": msg
            })
        return {
            "status": "error",
            "message": msg
        }
        
    try:
        db.add_custom_command(trigger, action_command)
        msg = f"I've learned a new macro. When you say '{trigger}', I will run '{action_command}'."
        if sio_client:
            sio_client.emit("core_status", {
                "event": "learn_command_success",
                "skill": "learn_command",
                "message": msg,
                "data": {
                    "trigger": trigger,
                    "action_command": action_command
                }
            })
        return {
            "status": "completed",
            "message": msg
        }
    except Exception as e:
        logger.exception("Failed to save custom command to SQLite")
        msg = f"Failed to learn macro due to database error: {str(e)}"
        return {
            "status": "error",
            "message": msg
        }
