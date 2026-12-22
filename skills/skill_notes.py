"""
Antigravity Notes Skill
Allows adding, listing, and deleting notes in the SQLite database.
"""
import logging
from core.db import db

logger = logging.getLogger("antigravity.skill_notes")

def handle(entities: dict, sio_client=None) -> dict:
    action = entities.get("action", "list")
    
    logger.info(f"Notes Skill activated: action={action}")
    
    if action == "add":
        content = entities.get("content", "").strip()
        if not content:
            return {"status": "error", "message": "Note content cannot be empty."}
            
        note_id = db.add_note(content)
        msg = f"I've saved your note: '{content}' (Note ID: {note_id})."
        
        if sio_client:
            sio_client.emit("core_status", {
                "event": "note_added",
                "skill": "notes",
                "message": msg,
                "data": {"id": note_id, "content": content}
            })
            
        return {"status": "completed", "message": msg}
        
    elif action == "delete":
        note_id = entities.get("note_id")
        if note_id is None:
            return {"status": "error", "message": "Please specify the ID of the note you want to delete."}
            
        success = db.delete_note(int(note_id))
        if success:
            msg = f"I have deleted note {note_id}."
        else:
            msg = f"I couldn't find a note with ID {note_id}."
            
        if sio_client:
            sio_client.emit("core_status", {
                "event": "note_deleted",
                "skill": "notes",
                "message": msg,
                "data": {"id": note_id, "success": success}
            })
            
        return {"status": "completed", "message": msg}
        
    else:
        # Default: list notes
        notes = db.get_notes()
        if not notes:
            msg = "You don't have any notes saved."
        else:
            msg = "Here are your saved notes:\n" + "\n".join([f"- Note {n['id']}: {n['content']}" for n in notes])
            
        if sio_client:
            sio_client.emit("core_status", {
                "event": "notes_listed",
                "skill": "notes",
                "message": msg,
                "data": {"notes": notes}
            })
            
        return {"status": "completed", "message": msg}
