import time
from core.logger import get_logger

logger = get_logger("antigravity.skill_gemini_query")

def handle(entities: dict, sio_client=None) -> dict:
    response = entities.get("response", "I'm not sure how to answer that.")
    query = entities.get("query", "")
    
    logger.info(f"Gemini query skill activated: query='{query}' -> response='{response}'")
    
    if sio_client:
        sio_client.emit("core_status", {
            "event": "gemini_thinking",
            "skill": "gemini_query",
            "message": "Generating Gemini response...",
            "data": {"query": query}
        })
        time.sleep(0.5)
        
        sio_client.emit("core_status", {
            "event": "gemini_response",
            "skill": "gemini_query",
            "message": response,
            "data": {
                "query": query,
                "response": response
            }
        })
        
    return {
        "status": "completed",
        "message": response
    }
