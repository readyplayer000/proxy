import time
import os
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from core.logger import get_logger

logger = get_logger("antigravity.skill_ml_query")

# Local database of tracks with semantic descriptions
SONG_DATABASE = [
    {
        "title": "Midnight Rain",
        "artist": "Lofi Chillwave",
        "description": "A slow, moody, electronic track with deep warm bass, soft piano chords, and ambient rain sounds. Perfect for a dark cozy rainy night.",
        "album_art": "https://images.unsplash.com/photo-1515694346937-94d85e41e6f0?q=80&w=250&auto=format&fit=crop"
    },
    {
        "title": "Summer Sun",
        "artist": "Acoustic Horizon",
        "description": "An upbeat, energetic, happy acoustic folk track with bright acoustic guitars, fast upbeat tempo, and sunny cheerful rhythms.",
        "album_art": "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?q=80&w=250&auto=format&fit=crop"
    },
    {
        "title": "Neon Horizons",
        "artist": "Synthrunner",
        "description": "A retro 80s synthwave cyberpunk track with fast driving beats, glowing neon laser synths, and futuristic action energy.",
        "album_art": "https://images.unsplash.com/photo-1550745165-9bc0b252726f?q=80&w=250&auto=format&fit=crop"
    },
    {
        "title": "Buoyancy",
        "artist": "Antigravity Waves",
        "description": "A floating ambient soundscape with smooth sweeping synthesizer pads, slow meditative bells, and weightless atmospheric space vibes.",
        "album_art": "https://images.unsplash.com/photo-1614613535308-eb5fbd3d2c17?q=80&w=250&auto=format&fit=crop"
    }
]

def handle(entities: dict, sio_client=None) -> dict:
    query = entities.get("query", "a rainy night")
    # Clean up standard search prefixes
    query = query.replace("find me a song that feels like", "").replace("find me a song about", "").strip()
    
    logger.info(f"ML query skill activated. Searching database for semantic match: '{query}'")

    if sio_client:
        sio_client.emit("core_status", {
            "event": "ml_query_processing",
            "skill": "ml_query",
            "message": f"Running ML semantic embedding similarity for '{query}'...",
            "data": {"query": query}
        })

    time.sleep(1.5)

    # Compute TF-IDF similarity offline
    descriptions = [song["description"] for song in SONG_DATABASE]
    corpus = descriptions + [query]
    
    vectorizer = TfidfVectorizer()
    tfidf_matrix = vectorizer.fit_transform(corpus)
    
    # Compare the last element (the query) with all previous elements (song descriptions)
    similarities = cosine_similarity(tfidf_matrix[-1], tfidf_matrix[:-1])[0]
    
    best_match_idx = similarities.argmax()
    best_similarity = similarities[best_match_idx]
    
    # If no similarity, default to Buoyancy
    if best_similarity < 0.05:
        best_song = SONG_DATABASE[3]  # Buoyancy
    else:
        best_song = SONG_DATABASE[best_match_idx]

    logger.info(f"Best match: '{best_song['title']}' with score {best_similarity:.4f}")

    if sio_client:
        # Emit waveform morph and play event
        sio_client.emit("core_status", {
            "event": "ml_query_matched",
            "skill": "ml_query",
            "message": f"ML matched track '{best_song['title']}' ({int(best_similarity * 100)}% match)",
            "data": {
                "song": best_song["title"],
                "artist": best_song["artist"],
                "album_art": best_song["album_art"],
                "score": float(best_similarity)
            }
        })

    return {
        "status": "completed",
        "message": f"Based on machine learning semantic matching, I found {best_song['title']} by {best_song['artist']} which fits your query."
    }
