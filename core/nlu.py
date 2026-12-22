import os
import re
import pickle
from typing import Dict, Any
from core.logger import get_logger

logger = get_logger("antigravity.nlu")

# Paths for ML models
VECTORIZER_PATH = "models/vectorizer.pkl"
CLASSIFIER_PATH = "models/clf.pkl"

INTENT_MAPPING = {
    "greeting": "gemini_query",
    "goodbye": "system",
    "thanks": "gemini_query",
    "affirmative": "gemini_query",
    "negative": "gemini_query",
    "get_time": "gemini_query",
    "get_date": "gemini_query",
    "get_weather": "weather",
    "set_alarm": "alarm",
    "cancel_alarm": "alarm",
    "set_reminder": "reminder",
    "cancel_reminder": "reminder",
    "play_music": "music",
    "stop_music": "music",
    "volume_control": "windows",
    "device_control_lights": "mqtt",
    "device_control_fan_ac": "mqtt",
    "general_query": "gemini_query",
    "tell_joke": "gemini_query",
    "capability_query": "system",
    "name_query": "gemini_query",
    "open_app": "windows",
    "search_web": "search",
    "small_talk": "gemini_query",
    "complaint": "gemini_query",
    "learn_command": "learn_command",
    "calculator": "calculator",
    "news": "news",
    "stocks": "stocks",
    "notes": "notes"
}

class NLU:
    def __init__(self):
        self.vectorizer = None
        self.classifier = None
        self.load_models()

    def load_models(self):
        if os.path.exists(VECTORIZER_PATH) and os.path.exists(CLASSIFIER_PATH):
            try:
                with open(VECTORIZER_PATH, "rb") as f:
                    self.vectorizer = pickle.load(f)
                with open(CLASSIFIER_PATH, "rb") as f:
                    self.classifier = pickle.load(f)
                logger.info("NLU Machine Learning models loaded successfully.")
            except Exception as e:
                logger.error(f"Failed to load NLU models: {e}. Falling back to rule-based classification.")
        else:
            logger.info("NLU models not found. Running in rule-based fallback mode.")

    def classify_intent(self, text: str) -> str:
        text_lower = text.lower()
        
        # If ML models are loaded, attempt ML inference first
        if self.vectorizer and self.classifier:
            try:
                X = self.vectorizer.transform([text_lower])
                probs = self.classifier.predict_proba(X)[0]
                max_prob = max(probs)
                intent = self.classifier.predict(X)[0]
                logger.info(f"ML intent prediction: {intent} (confidence: {max_prob * 100:.1f}%)")
                if max_prob >= 0.5:
                    return intent
                else:
                    logger.info(f"ML confidence {max_prob:.2f} is below 50% threshold. Falling back to rules.")
            except Exception as e:
                logger.error(f"ML prediction error: {e}. Falling back to rules.")
        
        # Rule-based fallback
        if "volume" in text_lower or "sound" in text_lower or "mute" in text_lower:
            return "windows"
        elif "lock" in text_lower:
            return "windows"
        elif "open" in text_lower or "launch" in text_lower:
            return "windows"
        elif "battery" in text_lower or "cpu" in text_lower or "system metrics" in text_lower:
            return "windows"
        elif "mail" in text_lower or "email" in text_lower:
            return "email"
        elif "amazon" in text_lower or "buy" in text_lower or "cart" in text_lower or "shop" in text_lower:
            return "amazon"
        elif "play" in text_lower or "song" in text_lower or "music" in text_lower or "spotify" in text_lower:
            return "music"
        elif "alarm" in text_lower or "timer" in text_lower:
            return "alarm"
        elif "note" in text_lower or "notes" in text_lower:
            return "notes"
        elif "weather" in text_lower or "forecast" in text_lower or "temperature" in text_lower:
            return "weather"
        elif "remind" in text_lower or "reminder" in text_lower:
            return "reminder"
        elif "screenshot" in text_lower or "screen" in text_lower or "capture" in text_lower or "terminal" in text_lower or "system" in text_lower or "shutdown" in text_lower or "restart" in text_lower or "sleep" in text_lower or "hibernate" in text_lower or "diagnostic" in text_lower or "security" in text_lower:
            return "system"
        elif "search" in text_lower or "wikipedia" in text_lower:
            return "search"
        elif "mqtt" in text_lower or "light" in text_lower or "thermostat" in text_lower:
            return "mqtt"
        elif "rainy" in text_lower or "night" in text_lower or "feel" in text_lower:
            return "ml_query"
        elif "when i say" in text_lower:
            return "learn_command"
        elif "plus" in text_lower or "minus" in text_lower or "divided" in text_lower or "multiplied" in text_lower or "percent" in text_lower or "calc" in text_lower:
            return "calculator"
        elif "news" in text_lower or "headline" in text_lower:
            return "news"
        elif "stock" in text_lower or "stocks" in text_lower or "market watch" in text_lower:
            return "stocks"
        
        return "gemini_query"

    def extract_entities(self, intent: str, text: str) -> Dict[str, Any]:
        entities = {}
        text_lower = text.lower()

        if intent == "windows":
            if "volume" in text_lower or "sound" in text_lower:
                entities["action"] = "volume"
                vol_match = re.search(r"(\d+)", text_lower)
                entities["volume"] = int(vol_match.group(1)) if vol_match else None
            elif "lock" in text_lower:
                entities["action"] = "lock"
            elif "open" in text_lower or "launch" in text_lower:
                entities["action"] = "launch"
                
                # Check for target browser request (e.g. "in edge", "in edge browser", "in chrome")
                if "edge" in text_lower:
                    entities["browser"] = "edge"
                elif "chrome" in text_lower and "open chrome" not in text_lower:
                    entities["browser"] = "chrome"
                elif "firefox" in text_lower and "open firefox" not in text_lower:
                    entities["browser"] = "firefox"

                matched_app = None
                app_list = ["youtube", "google", "chrome", "explorer", "paint", "whatsapp", "spotify", "discord", "slack", "notepad", "calculator", "firefox", "edge"]
                for app in app_list:
                    if app in text_lower and app != entities.get("browser"):
                        matched_app = app
                        break
                if matched_app:
                    entities["app"] = matched_app
                else:
                    app_match = re.search(r"(?:open|launch)\s+(?:the\s+)?([a-z0-9\s]+)", text_lower)
                    raw_app = app_match.group(1).strip() if app_match else None
                    if raw_app:
                        # Clean browser suffix from raw app name
                        raw_app = re.sub(r"\s+in\s+(?:edge|chrome|firefox)(?:\s+browser)?", "", raw_app).strip()
                        # Phonetic & mishearing overrides
                        if raw_app in ["obama", "u tube", "you tube", "yutube", "yo tube", "you two", "utube"]:
                            raw_app = "youtube"
                        import difflib
                        matches = difflib.get_close_matches(raw_app, app_list, n=1, cutoff=0.5)
                        matched_app = matches[0] if matches else raw_app
                    entities["app"] = matched_app
            else:
                entities["action"] = "status"

        elif intent == "email":
            # Extract email address or name, subject, and attachment
            to_match = re.search(r"(?:to|send to)\s+([\w\.-]+@[\w\.-]+|[\w]+)", text_lower)
            subject_match = re.search(r"subject\s+['\"]?([^'\"^\n]+)['\"]?", text_lower)
            attach_match = re.search(r"(?:attach|attachment)\s+([/\\\w\.-]+)", text_lower)
            
            entities["to"] = to_match.group(1) if to_match else "bob@example.com"
            entities["subject"] = subject_match.group(1) if subject_match else "Project Alpha Update"
            entities["attachment"] = attach_match.group(1) if attach_match else None
            entities["body"] = "Sent automatically via Antigravity Assistant."

        elif intent == "amazon":
            # Extract search query
            product_match = re.search(r"(?:search for|buy|add)\s+([a-zA-Z0-9\s]+?)(?:\s+on\s+amazon|\s+to\s+cart|$)", text_lower)
            entities["product"] = product_match.group(1).strip() if product_match else "futuristic glass panel"

        elif intent == "music":
            # Extract song and optional artist
            song_match = re.search(r"(?:play|song)\s+([a-zA-Z0-9\s]+?)(?:\s+by\s+([a-zA-Z0-9\s]+))?$", text_lower)
            entities["song"] = song_match.group(1).strip() if song_match else "Buoyancy"
            entities["artist"] = song_match.group(2).strip() if (song_match and len(song_match.groups()) > 1 and song_match.group(2)) else "Antigravity Waves"

        elif intent == "weather":
            # Extract city name
            city_match = re.search(r"(?:in|for)\s+([a-zA-Z\s]+)$", text_lower)
            entities["location"] = city_match.group(1).strip() if city_match else "london"

        elif intent == "alarm":
            # Extract time or duration
            time_match = re.search(r"(?:at|for)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?|\d+\s*(?:minutes|seconds|hours))", text_lower)
            entities["time"] = time_match.group(1) if time_match else "10 seconds"
            entities["label"] = "Antigravity Wakeup"

        elif intent == "reminder":
            # Extract text to remind and time
            remind_match = re.search(r"(?:remind me to|reminder to)\s+(.+?)(?:\s+at|\s+in|$)", text_lower)
            time_match = re.search(r"(?:at|in)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?|\d+\s*(?:minutes|seconds|hours))", text_lower)
            entities["message"] = remind_match.group(1).strip() if remind_match else "Check antigravity levitation balance"
            entities["time"] = time_match.group(1) if time_match else "5 minutes"

        elif intent == "notes":
            if "delete" in text_lower or "remove" in text_lower:
                entities["action"] = "delete"
                note_id_match = re.search(r"(\d+)", text_lower)
                entities["note_id"] = int(note_id_match.group(1)) if note_id_match else None
            elif "add" in text_lower or "write" in text_lower or "create" in text_lower or "save" in text_lower:
                entities["action"] = "add"
                note_match = re.search(r"(?:add|write|create|save)(?:\s+a|\s+new)?\s+note\s+(?:to|that)?\s+(.+)$", text_lower)
                if not note_match:
                    note_match = re.search(r"note\s+(.+)$", text_lower)
                entities["content"] = note_match.group(1).strip() if note_match else "Empty note content."
            else:
                entities["action"] = "list"

        elif intent == "system":
            if "screenshot" in text_lower or "screen" in text_lower or "capture" in text_lower:
                entities["action"] = "screenshot"
            elif "terminal" in text_lower or "query" in text_lower or "diagnostic" in text_lower:
                entities["action"] = "terminal"
            elif "shutdown" in text_lower:
                entities["action"] = "shutdown"
            elif "restart" in text_lower:
                entities["action"] = "restart"
            elif "sleep" in text_lower:
                entities["action"] = "sleep"
            elif "hibernate" in text_lower:
                entities["action"] = "hibernate"
            elif "disable security" in text_lower or "disable voice" in text_lower or "disable lock" in text_lower or "disable biometrics" in text_lower:
                entities["action"] = "disable_security"
            elif "enable security" in text_lower or "enable voice" in text_lower or "enable lock" in text_lower or "enable biometrics" in text_lower or "security lock" in text_lower:
                entities["action"] = "enable_security"
            else:
                entities["action"] = "status"

        elif intent == "mqtt":
            # Extract device name (light, fan, ac, thermostat, tv, geyser, heater, door)
            device = "light"
            for d in ["light", "fan", "ac", "thermostat", "tv", "air purifier", "geyser", "heater", "door"]:
                if d in text_lower:
                    device = d
                    break
            
            # Determine state (on, off, increase, decrease, set)
            state = "toggle"
            if "on" in text_lower or "brighten" in text_lower or "increase" in text_lower:
                state = "on"
            elif "off" in text_lower or "dim" in text_lower or "decrease" in text_lower:
                state = "off"
                
            entities["device"] = device
            entities["state"] = state
            
            # Extract numeric value if any
            val_match = re.search(r"(\d+)", text_lower)
            if val_match:
                entities["value"] = int(val_match.group(1))

        elif intent == "gemini_query":
            entities["query"] = text
            # Local conversation rules in case Gemini API is rate-limited
            if "hello" in text_lower or "hi" in text_lower or "hey" in text_lower or "morning" in text_lower or "evening" in text_lower or "afternoon" in text_lower:
                entities["response"] = "Hello! I am here and ready to help you."
            elif "time" in text_lower:
                from datetime import datetime
                entities["response"] = f"The current local time is {datetime.now().strftime('%I:%M %p')}."
            elif "date" in text_lower or "day" in text_lower or "today" in text_lower:
                from datetime import datetime
                entities["response"] = f"Today is {datetime.now().strftime('%A, %B %d, %Y')}."
            elif "who are you" in text_lower or "your name" in text_lower:
                entities["response"] = "I am Proxy, your glassmorphism spatial desktop assistant."
            elif "joke" in text_lower or "funny" in text_lower or "pun" in text_lower:
                import random
                jokes = [
                    "Why don't scientists trust atoms? Because they make up everything!",
                    "What do you call a fake noodle? An impasta!",
                    "Why did the math book look sad? Because it had too many problems.",
                    "Why did the scarecrow win an award? Because he was outstanding in his field!",
                    "What's orange and sounds like a parrot? A carrot!"
                ]
                entities["response"] = random.choice(jokes)
            elif "thanks" in text_lower or "thank you" in text_lower or "appreciate" in text_lower:
                entities["response"] = "You're very welcome! Let me know if there's anything else I can do."
            elif "what can you do" in text_lower or "list your commands" in text_lower or "capable of" in text_lower or "features" in text_lower:
                entities["response"] = "I can set alarms and reminders, play music, show the weather, control system volume, open apps, perform web searches, and chat with you using Gemini."
            elif "feel" in text_lower or "happy" in text_lower or "sad" in text_lower or "emotions" in text_lower or "tired" in text_lower or "human" in text_lower:
                entities["response"] = "I don't have feelings or get tired, but I'm always happy to assist you!"
            elif "wrong" in text_lower or "incorrect" in text_lower or "not helpful" in text_lower or "misunderstood" in text_lower:
                entities["response"] = "I apologize for the misunderstanding. Let's try that again. How can I help you?"
            else:
                entities["response"] = "Operating in local offline assistant mode. All device controls (apps, volume, music, alarms) remain fully functional."

        elif intent == "learn_command":
            match = re.search(r"when i say\s+(.+?)\s+do\s+(.+)$", text_lower)
            if match:
                entities["trigger"] = match.group(1).strip()
                entities["action_command"] = match.group(2).strip()
            else:
                entities["trigger"] = None
                entities["action_command"] = None

        elif intent == "calculator":
            entities["expression"] = text

        elif intent == "news":
            entities["query"] = text

        elif intent == "stocks":
            symbols = ["aapl", "msft", "tsla", "googl", "nvda"]
            matched_symbol = "aapl"
            for sym in symbols:
                if sym in text_lower:
                    matched_symbol = sym
                    break
            entities["symbol"] = matched_symbol

        return entities

    def process(self, text: str) -> Dict[str, Any]:
        text_clean = text.lower().strip()
        text_clean = re.sub(r"[?.!]$", "", text_clean).strip()
        
        # Phonetic voice mishearing normalization
        phonetic_map = {
            "open obama": "open youtube",
            "launch obama": "open youtube",
            "open u tube": "open youtube",
            "open you tube": "open youtube",
            "open yutube": "open youtube",
            "open yo tube": "open youtube",
            "open you two": "open youtube"
        }
        for misheard, corrected in phonetic_map.items():
            if misheard in text_clean:
                text_clean = text_clean.replace(misheard, corrected)
                text = text.replace(misheard, corrected)

        # Intercept custom commands from SQLite
        from core.db import db
        custom_action = db.get_custom_command(text_clean)
        if custom_action:
            logger.info(f"Custom macro trigger matched: '{text_clean}' -> running command: '{custom_action}'")
            text = custom_action
            
        # Local NLU classification check
        raw_intent = self.classify_intent(text)
        mapped_intent = INTENT_MAPPING.get(raw_intent, raw_intent)
        logger.info(f"Local ML raw prediction: '{raw_intent}' | Mapped to: '{mapped_intent}'")

        # If it's a local device action or time/date query, resolve immediately offline with 0 latency
        if mapped_intent in ["windows", "music", "alarm", "reminder", "weather", "system", "calculator", "notes", "news", "stocks"]:
            entities = self.extract_entities(mapped_intent, text)
            entities["raw_command"] = text
            return {
                "command": text,
                "intent": mapped_intent,
                "entities": entities
            }

        # Otherwise, for general knowledge queries, attempt LLM processing (NVIDIA NIM / Gemini)
        try:
            from core.gemini_client import query_gemini
            gemini_res = query_gemini(text)
            if gemini_res and "intent" in gemini_res:
                logger.info(f"Using LLM NLU result for: '{text}' -> {gemini_res}")
                intent = gemini_res["intent"]
                entities = gemini_res.get("entities", {})
                entities["raw_command"] = text
                
                # Apply intent mapping
                mapped_intent = INTENT_MAPPING.get(intent, intent)
                if mapped_intent != intent:
                    logger.info(f"Mapping intent '{intent}' to '{mapped_intent}' for execution")
                    intent = mapped_intent
                
                return {
                    "command": text,
                    "intent": intent,
                    "entities": entities
                }
        except Exception as e:
            logger.error(f"Error calling LLM NLU, falling back to local result: {e}")

        # Local fallback for general queries
        entities = self.extract_entities(mapped_intent, text)
        entities["raw_command"] = text
        return {
            "command": text,
            "intent": mapped_intent,
            "entities": entities
        }

nlu = NLU()
