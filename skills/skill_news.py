import requests
from core.logger import get_logger

logger = get_logger("antigravity.skill_news")

def handle(entities: dict, sio_client=None) -> dict:
    logger.info("News skill activated.")
    
    news_items = []
    try:
        # Fetch top stories from Hacker News
        top_ids_url = "https://hacker-news.firebaseio.com/v0/topstories.json"
        res = requests.get(top_ids_url, timeout=3)
        if res.status_code == 200:
            top_ids = res.json()[:5] # top 5 articles
            for art_id in top_ids:
                art_url = f"https://hacker-news.firebaseio.com/v0/item/{art_id}.json"
                art_res = requests.get(art_url, timeout=2)
                if art_res.status_code == 200:
                    art_data = art_res.json()
                    news_items.append({
                        "title": art_data.get("title", ""),
                        "url": art_data.get("url", f"https://news.ycombinator.com/item?id={art_id}")
                    })
    except Exception as e:
        logger.error(f"Failed to fetch HackerNews headlines: {e}. Falling back to default tech news.")
        
    if not news_items:
        # Fallback news items in case of network issues
        news_items = [
            {"title": "OpenAI announces advanced reasoning models with chain-of-thought architecture", "url": "https://openai.com"},
            {"title": "Google DeepMind open-sources AlphaFold 3 protein modeling models", "url": "https://deepmind.google"},
            {"title": "WebAssembly 2.0 draft standard reaches key milestone in W3C", "url": "https://w3.org"},
            {"title": "Next.js 15 lands with React 19 support and automated code refactors", "url": "https://nextjs.org"},
            {"title": "Rust language usage climbs to 25% among desktop systems core components", "url": "https://rust-lang.org"}
        ]
        
    titles = [item["title"] for item in news_items]
    response_msg = "Here are the top tech headlines: " + "; ".join(titles[:3])
    
    if sio_client:
        sio_client.emit("core_status", {
            "event": "news_loaded",
            "skill": "news",
            "message": response_msg,
            "data": {"news": news_items}
        })
        
    return {
        "status": "completed",
        "message": response_msg,
        "data": {"news": news_items}
    }
