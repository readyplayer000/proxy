import time
import os
import requests
from core.logger import get_logger

logger = get_logger("antigravity.skill_search")

def handle(entities: dict, sio_client=None) -> dict:
    query = entities.get("query", "quantum computing")
    logger.info(f"Search skill activated: query={query}")

    if sio_client:
        sio_client.emit("core_status", {
            "event": "search_started",
            "skill": "search",
            "message": f"Searching Wikipedia for '{query}'...",
            "data": {"query": query}
        })

    time.sleep(1.2)

    use_mock = os.getenv("USE_MOCK_SERVICES", "false").lower() == "true"
    
    if use_mock:
        logger.info(f"[MOCK SEARCH] Searching for '{query}'...")
        summary = f"{query.title()} is a simulated search topic. In physics, it represents a state where information is processed via quantum mechanical processes, exhibiting properties of superposition and entanglement."
        
        if sio_client:
            sio_client.emit("core_status", {
                "event": "search_completed",
                "skill": "search",
                "message": f"Summary for '{query}' loaded.",
                "data": {
                    "query": query,
                    "title": query.title(),
                    "summary": summary,
                    "url": f"https://en.wikipedia.org/wiki/{query.replace(' ', '_')}"
                }
            })
        return {
            "status": "completed",
            "message": f"Here is what I found for {query}: {summary}"
        }

    try:
        # Search Wikipedia API
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{query.replace(' ', '_')}"
        response = requests.get(url, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            title = data.get("title", query.title())
            summary = data.get("extract", "No description available.")
            link = data.get("content_urls", {}).get("desktop", {}).get("page", "")
            
            if sio_client:
                sio_client.emit("core_status", {
                    "event": "search_completed",
                    "skill": "search",
                    "message": f"Summary for '{title}' loaded.",
                    "data": {
                        "query": query,
                        "title": title,
                        "summary": summary,
                        "url": link
                    }
                })
            
            return {
                "status": "completed",
                "message": f"According to Wikipedia: {summary}"
            }
        else:
            return {
                "status": "error",
                "message": f"I couldn't find any information on '{query}' on Wikipedia."
            }
    except Exception as e:
        logger.error(f"Search API error: {e}")
        return {
            "status": "error",
            "message": f"I encountered an error searching for {query}: {str(e)}."
        }
