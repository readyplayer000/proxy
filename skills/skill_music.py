import time
import os
from core.logger import get_logger

logger = get_logger("antigravity.skill_music")

def handle(entities: dict, sio_client=None) -> dict:
    song = entities.get("song", "Buoyancy")
    artist = entities.get("artist", "Antigravity Waves")
    volume = entities.get("volume", None)
    action = entities.get("action", "play")

    logger.info(f"Music skill activated: action={action}, song={song}, artist={artist}")

    if volume:
        # User requested to adjust volume
        if sio_client:
            sio_client.emit("core_status", {
                "event": "music_volume",
                "skill": "music",
                "message": f"Adjusting volume to {volume}%...",
                "data": {"volume": volume}
            })
        return {
            "status": "completed",
            "message": f"Volume adjusted to {volume} percent."
        }

    if action == "skip":
        if sio_client:
            sio_client.emit("core_status", {
                "event": "music_skipped",
                "skill": "music",
                "message": "Skipping to next track...",
            })
        return {
            "status": "completed",
            "message": "Skipping to the next track."
        }

    # Play song flow
    # Check if they requested to play on YouTube
    raw_command = entities.get("raw_command", "").lower()
    if "youtube" in raw_command or "in youtube" in raw_command or "on youtube" in raw_command:
        import urllib.parse
        import subprocess
        
        # Clean song name (remove suffixes like "on youtube", "in youtube")
        clean_song = song.lower()
        for suffix in ["on youtube", "in youtube", "on youtube", "in youtube"]:
            if clean_song.endswith(suffix):
                clean_song = clean_song[:-len(suffix)].strip()
        clean_song = clean_song.replace("on youtube", "").replace("in youtube", "").strip()
        
        search_term = clean_song
        if artist and artist.lower() not in clean_song and artist != "antigravity waves":
            search_term += f" {artist}"
            
        url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(search_term)}"
        logger.info(f"YouTube music search triggered: {search_term} -> {url}")
        
        if sio_client:
            sio_client.emit("core_status", {
                "event": "music_playing",
                "skill": "music",
                "message": f"Playing '{clean_song}' on YouTube...",
                "data": {
                    "song": clean_song,
                    "artist": artist if artist != "antigravity waves" else "YouTube",
                    "album_art": "https://images.unsplash.com/photo-1614613535308-eb5fbd3d2c17?q=80&w=250&auto=format&fit=crop",
                    "duration": 180,
                    "progress": 0
                }
            })
            
        try:
            if hasattr(os, 'startfile'):
                os.startfile(url)
            else:
                subprocess.Popen(["powershell", "-NoProfile", "-Command", f"Start-Process '{url}'"])
        except Exception:
            import webbrowser
            webbrowser.open(url)
            
        return {
            "status": "completed",
            "message": f"I have opened YouTube to play '{clean_song}' for you."
        }

    # Load local music files from user Music folder if available
    local_song_path = None
    try:
        music_dir = os.path.expanduser("~/Music")
        if os.path.exists(music_dir):
            local_files = [f for f in os.listdir(music_dir) if f.endswith(".mp3")]
            if local_files:
                logger.info(f"Local Music Folder Scan: Found {len(local_files)} mp3 files.")
                matched_file = None
                if song and song != "Buoyancy":
                    # Try to find a match
                    for f in local_files:
                        if song.lower() in f.lower():
                            matched_file = f
                            break
                if not matched_file:
                    # Random choice if no specific song matched
                    import random
                    matched_file = random.choice(local_files)
                
                if matched_file:
                    local_song_path = os.path.join(music_dir, matched_file)
                    song = matched_file.replace(".mp3", "")
                    artist = "Local Audio File"
                    logger.info(f"Resolved to local file: {local_song_path}")
    except Exception as e:
        logger.error(f"Error scanning local Music folder: {e}")

    # If no local MP3 file was found, fall back to searching and playing on YouTube
    if not local_song_path:
        import urllib.parse
        import subprocess
        
        search_term = song
        if artist and artist != "Antigravity Waves" and artist.lower() not in song.lower():
            search_term += f" {artist}"
            
        url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(search_term)}"
        logger.info(f"Fallback YouTube music playback for: '{search_term}' -> {url}")
        
        if sio_client:
            sio_client.emit("open_web_url", {"url": url, "title": f"YouTube: {search_term}"})
            sio_client.emit("core_status", {
                "event": "music_playing",
                "skill": "music",
                "message": f"Playing '{search_term}' on YouTube...",
                "data": {
                    "song": song,
                    "artist": artist if artist != "Antigravity Waves" else "YouTube",
                    "album_art": "https://images.unsplash.com/photo-1614613535308-eb5fbd3d2c17?q=80&w=250&auto=format&fit=crop",
                    "duration": 180,
                    "progress": 0
                }
            })
            
        try:
            if hasattr(os, 'startfile'):
                os.startfile(url)
            else:
                subprocess.Popen(["powershell", "-NoProfile", "-Command", f"Start-Process '{url}'"])
        except Exception:
            import webbrowser
            webbrowser.open(url)
            
        return {
            "status": "completed",
            "message": f"I have opened YouTube to play '{song}' for you."
        }

    # Broadcast local playback event to UI
    if sio_client:
        sio_client.emit("core_status", {
            "event": "music_playing",
            "skill": "music",
            "message": f"Playing '{song}' by {artist}",
            "data": {
                "song": song,
                "artist": artist,
                "album_art": "https://images.unsplash.com/photo-1614613535308-eb5fbd3d2c17?q=80&w=250&auto=format&fit=crop",
                "duration": 180,
                "progress": 0
            }
        })

    return {
        "status": "completed",
        "message": f"Now playing {song} by {artist}."
    }
