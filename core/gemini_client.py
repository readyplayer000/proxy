import os
import json
import re
try:
    import google.generativeai as genai
    HAS_GENAI = True
except ImportError:
    genai = None
    HAS_GENAI = False

from core.logger import get_logger

logger = get_logger("antigravity.gemini_client")

# Load API key
api_key = os.getenv("GEMINI_API_KEY")
if api_key and HAS_GENAI:
    try:
        genai.configure(api_key=api_key)
        logger.info("Gemini API client configured successfully.")
    except Exception as e:
        logger.error(f"Error configuring Gemini API: {e}")
else:
    logger.info("Gemini client running in local fallback mode.")

SYSTEM_PROMPT = """
You are the advanced NLU brain of the "Proxy Apex" AI voice assistant.
Your task is to analyze the user's spoken or written command/question and classify it into one of the following intents:
1. "windows" - system settings like volume, locking screen, opening/launching desktop applications.
2. "email" - sending emails.
3. "amazon" - searching or adding items to the Amazon shopping cart.
4. "alarm" - setting alarms.
5. "reminder" - setting reminders.
6. "weather" - checking the weather.
7. "music" - playing music.
8. "system" - taking screenshots, shutting down, system status.
9. "learn_command" - when the user defines a custom command trigger macro (e.g., "when I say hello do open notepad"). Extract entities "trigger" and "action_command".
10. "calculator" - mathematical queries or percentage calculations (e.g., "what is 25 plus 17", "increase 100 by 10%"). Extract entity "expression".
11. "news" - checking tech headlines or tech news.
12. "stocks" - checking stock prices (e.g., "stock price of tesla", "market watch nvda"). Extract entity "symbol".
13. "gemini_query" - any general question, query, search, or conversation that does not map to the specific local device intents above.

CRITICAL RULES:
1. The input comes from an STT engine and may contain phonetic mistakes. Auto-correct them to determine the true intent.
2. Extract the ACTUAL app name, song, or search query.
3. For "gemini_query", provide a direct, concise, conversational answer suitable for voice output (no markdown or emojis).

For intents 1-12 (local device commands), output a JSON object containing:
{
  "intent": "<intent_name>",
  "entities": {
     # Extracted entities. Examples:
     # for windows: "action" ("volume", "lock", "launch", "status"), "volume" (integer), "app" (string).
     # for amazon: "product" (string).
     # for alarm: "time" (string), "label" (string).
     # for reminder: "message" (string), "time" (string).
     # for weather: "location" (string).
     # for music: "song" (string), "artist" (string).
     # for system: "action" ("screenshot", "terminal", "shutdown", "status").
     # for learn_command: "trigger" (string), "action_command" (string).
     # for calculator: "expression" (string).
     # for stocks: "symbol" (string).
  }
}

For intent 13 ("gemini_query"), answer directly and output:
{
  "intent": "gemini_query",
  "entities": {
     "query": "<corrected_user_query>",
     "response": "<your_accurate_answer>"
  }
}

Ensure your response is valid JSON only. Do not wrap in markdown code blocks.
"""

# Rolling chat history to support conversational memory (questions & answers)
chat_history = []

def query_nvidia(text: str, system_prompt: str = SYSTEM_PROMPT) -> str:
    """
    Queries NVIDIA's OpenAI-compatible NIM endpoint.
    """
    import requests
    nv_key = os.getenv("NVIDIA_API_KEY")
    if not nv_key:
        return None
        
    url = "https://integrate.api.nvidia.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {nv_key}",
        "Content-Type": "application/json"
    }
    
    nv_model = os.getenv("NVIDIA_MODEL", "meta/llama-3.3-70b-instruct")
    payload = {
        "model": nv_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text}
        ],
        "temperature": 0.2,
        "max_tokens": 1024
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        if response.status_code == 200:
            res_data = response.json()
            content = res_data["choices"][0]["message"]["content"].strip()
            return content
        else:
            logger.error(f"NVIDIA API error: {response.status_code} - {response.text}")
    except Exception as e:
        logger.error(f"Error querying NVIDIA API: {e}")
        
    return None

def query_gemini(text: str) -> dict:
    global api_key, chat_history
    # Attempt to reload dynamically in case it was written to .env during runtime
    from dotenv import load_dotenv
    load_dotenv(override=True)
    
    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    
    # Format rolling conversation history to feed context to the model
    history_str = ""
    if chat_history:
        history_str = "Conversation History:\n"
        for q, a in chat_history[-20:]:
            history_str += f"User: {q}\nAssistant: {a}\n"
        history_str += "\n"
        
    from core.db import db
    lang = db.get_setting("language", "en")
    lang_instruction = "\nIMPORTANT: You must write your response in Hindi language (using Devanagari script)." if lang == "hi" else ""
    
    full_prompt = f"{history_str}User command/question: {text}{lang_instruction}"
    
    if nv_key:
        logger.info("NVIDIA API Key detected. Routing query through NVIDIA NIM model.")
        nv_response = query_nvidia(full_prompt, SYSTEM_PROMPT)
        if nv_response:
            try:
                # Strip markdown wrapper if any
                cleaned_response = nv_response.strip()
                if cleaned_response.startswith("```"):
                    cleaned_response = re.sub(r"^```(?:json)?\n|```$", "", cleaned_response, flags=re.MULTILINE).strip()
                data = json.loads(cleaned_response)
                logger.info(f"NVIDIA NLU response: {data}")
                
                # Save response to history to maintain context
                if len(text) > 8:
                    if data.get("intent") == "gemini_query":
                        resp_text = data.get("entities", {}).get("response", "")
                        if resp_text:
                            chat_history.append((text, resp_text))
                    else:
                        chat_history.append((text, f"Executing intent '{data.get('intent')}'"))
                    
                return data
            except Exception as e:
                logger.error(f"Failed to parse NVIDIA response as JSON: {e}. Output: {nv_response}")
                # Fall back to Gemini...

    if not api_key:
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key and HAS_GENAI:
            try:
                genai.configure(api_key=api_key)
                logger.info("Gemini API client re-configured during runtime.")
            except Exception as e:
                logger.error(f"Error configuring Gemini: {e}")
            
    if not api_key:
        return None
        
    models_to_try = ['gemini-2.5-flash', 'gemini-1.5-flash', 'gemini-1.5-pro']
    
    # Format rolling conversation history to feed context to the model
    history_str = ""
    if chat_history:
        history_str = "Conversation History:\n"
        for q, a in chat_history[-20:]:
            history_str += f"User: {q}\nAssistant: {a}\n"
        history_str += "\n"
        
    from core.db import db
    lang = db.get_setting("language", "en")
    lang_instruction = "\nIMPORTANT: You must write your response in Hindi language (using Devanagari script)." if lang == "hi" else ""
    
    full_prompt = f"{history_str}User command/question: {text}{lang_instruction}"
    
    for model_name in models_to_try:
        try:
            logger.info(f"Attempting query with model: {model_name}")
            model = genai.GenerativeModel(
                model_name=model_name,
                system_instruction=SYSTEM_PROMPT
            )
            response = model.generate_content(
                contents=full_prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            
            if response and response.text:
                data = json.loads(response.text)
                logger.info(f"Gemini NLU response from {model_name}: {data}")
                
                # Save response to history to maintain context (filter out short/garbage queries)
                if len(text) > 8:
                    if data.get("intent") == "gemini_query":
                        resp_text = data.get("entities", {}).get("response", "")
                        if resp_text:
                            chat_history.append((text, resp_text))
                    else:
                        chat_history.append((text, f"Executing intent '{data.get('intent')}'"))
                    
                return data
        except Exception as e:
            logger.warning(f"Failed to query {model_name}: {e}. Trying next model...")
            
    logger.error("All Gemini API models failed or hit quota limits.")
    return None

CORRECTION_SYSTEM_PROMPT = """You are an expert AI speech transcript editor. 
Your task is to correct speech-to-text transcription errors (homophones, phonetic spelling errors, typos, spacing, etc.) based on the context of personal desktop assistant commands.
Specifically:
- Correct application names: "whats up" or "what's up" -> "whatsapp", "spoti fly" or "spoti play" or "spotify play" -> "spotify", "chrome" -> "chrome", "calculation" or "calc" -> "calculator", "notepads" -> "notepad".
- Correct other key jargon: "buoyancy" -> "buoyancy", "antigravity" -> "antigravity".
- Preserve capitalization and formatting where it makes sense, but ensure the resulting text is semantically accurate.

Rules:
1. Do NOT add any conversational filler, meta-commentary, explanations, or introductory text (like 'Here is the corrected sentence:').
2. Output ONLY the corrected text. If the input transcript is correct and has no obvious errors, output the input verbatim.
"""

def correct_sentence(text: str) -> str:
    """
    Applies an LLM-based post-processing correction layer to raw speech transcripts.
    """
    global api_key
    
    from dotenv import load_dotenv
    load_dotenv(override=True)
    nv_key = os.getenv("NVIDIA_API_KEY")
    
    if nv_key:
        logger.info("NVIDIA Key detected for speech correction.")
        nv_response = query_nvidia(text, CORRECTION_SYSTEM_PROMPT)
        if nv_response:
            corrected = nv_response.strip()
            corrected = re.sub(r'^["\'`]+|["\'`]+$', '', corrected).strip()
            logger.info(f"NVIDIA Speech correction output: '{corrected}'")
            return corrected

    if not api_key:
        return text

    try:
        logger.info(f"Attempting LLM speech correction for: '{text}'")
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
            system_instruction=CORRECTION_SYSTEM_PROMPT
        )
        response = model.generate_content(text)
        if response and response.text:
            corrected = response.text.strip()
            # Strip outer quotes if the model wrapped the output
            corrected = re.sub(r'^["\'`]+|["\'`]+$', '', corrected).strip()
            logger.info(f"Speech correction output: '{corrected}'")
            return corrected
    except Exception as e:
        logger.error(f"Error in speech correction layer: {e}")
        
    return text

def query_gemini_stream(prompt: str, system_prompt: str):
    """
    Streams content from Gemini using stream=True, yielding chunks of text.
    """
    global api_key
    
    from dotenv import load_dotenv
    load_dotenv(override=True)
    nv_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    
    if nv_key:
        logger.info("Streaming via NVIDIA NIM chat completions...")
        import requests
        url = "https://integrate.api.nvidia.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {nv_key}",
            "Content-Type": "application/json"
        }
        nv_model = os.getenv("NVIDIA_MODEL", "meta/llama-3.3-70b-instruct")
        payload = {
            "model": nv_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2,
            "max_tokens": 1024,
            "stream": True
        }
        try:
            response = requests.post(url, json=payload, headers=headers, stream=True, timeout=10)
            if response.status_code == 200:
                for line in response.iter_lines():
                    if line:
                        decoded_line = line.decode('utf-8').strip()
                        if decoded_line.startswith("data: "):
                            data_str = decoded_line[6:]
                            if data_str == "[DONE]":
                                break
                            try:
                                chunk_json = json.loads(data_str)
                                delta = chunk_json["choices"][0].get("delta", {})
                                chunk_text = delta.get("content", "")
                                # If content is None/empty (reasoning chunk), fallback to reasoning_content if present
                                if not chunk_text:
                                    chunk_text = delta.get("reasoning_content", "")
                                if chunk_text:
                                    yield chunk_text
                            except Exception:
                                pass
                return
            else:
                logger.error(f"NVIDIA stream status: {response.status_code}")
        except Exception as e:
            logger.error(f"NVIDIA stream error: {e}")

    if not api_key:
        yield "Gemini API key is not configured."
        return

    try:
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
            system_instruction=system_prompt
        )
        response = model.generate_content(prompt, stream=True)
        for chunk in response:
            if chunk.text:
                yield chunk.text
    except Exception as e:
        logger.error(f"Error during Gemini streaming: {e}")
        err_str = str(e)
        if "429" in err_str or "Quota" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            yield "Gemini API rate limit reached. Operating in offline assistant mode."
        else:
            yield "Service temporarily unavailable. Operating in offline assistant mode."

def analyze_image(image_path: str, prompt: str) -> str:
    """
    Performs multi-modal image analysis using Gemini 2.5 Flash.
    """
    global api_key
    # Attempt to reload dynamically in case it was written to .env during runtime
    if not api_key:
        from dotenv import load_dotenv
        load_dotenv(override=True)
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            logger.info("Gemini API client configured for vision.")
            
    if not api_key:
        return "Error: Gemini API key is not configured."

    try:
        from PIL import Image
        img = Image.open(image_path)
        logger.info(f"Analyzing image {image_path} with Gemini...")
        model = genai.GenerativeModel('gemini-2.5-flash')
        response = model.generate_content([prompt, img])
        if response and response.text:
            return response.text.strip()
        return "Failed to analyze screenshot."
    except Exception as e:
        logger.error(f"Error in Gemini image analysis: {e}")
        err_str = str(e)
        if "429" in err_str or "Quota" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            return "Vision analysis rate limited. Screenshot captured successfully."
        return f"Error in screen scanner analysis: {str(e)}"
