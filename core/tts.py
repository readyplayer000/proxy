import os
import base64
import tempfile
from typing import Optional, Tuple
from core.logger import get_logger

logger = get_logger("antigravity.tts")

class TTS:
    def __init__(self):
        self.engine = None
        self.use_mock = os.getenv("USE_MOCK_SERVICES", "false").lower() == "true"
        self.init_engine()

    def init_engine(self):
        # Force web browser SpeechSynthesis to avoid SAPI COM multi-threaded hangs on Windows
        self.engine = None
        logger.info("Using web browser SpeechSynthesis for TTS to avoid SAPI COM threading hangs.")

    def speak_local(self, text: str):
        """
        Synthesizes and speaks text directly on the host machine's speakers.
        """
        if self.engine:
            try:
                self.engine.say(text)
                self.engine.runAndWait()
            except Exception as e:
                logger.error(f"Error executing local TTS speaking: {e}")
        else:
            logger.info(f"Local TTS Speak (Log only): '{text}'")

    def generate_speech_audio(self, text: str) -> Tuple[Optional[str], bool]:
        """
        Generates TTS audio and returns (base64_audio_data, fallback_to_browser).
        If offline engine is not available, tells the UI to speak using SpeechSynthesis.
        """
        if not self.engine or self.use_mock:
            logger.info(f"TTS offline synthesis skipped. Requesting UI browser voice fallback for: '{text}'")
            return None, True

        try:
            # Create a temporary file to save the wav output
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_audio:
                temp_path = temp_audio.name
            
            logger.info(f"Synthesizing speech to temporary file {temp_path}...")
            self.engine.save_to_file(text, temp_path)
            self.engine.runAndWait()
            
            if os.path.exists(temp_path) and os.path.getsize(temp_path) > 0:
                with open(temp_path, "rb") as audio_file:
                    audio_data = audio_file.read()
                
                # Clean up temp file
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

                base64_audio = base64.b64encode(audio_data).decode("utf-8")
                logger.info(f"Speech audio generated successfully ({len(base64_audio)} base64 chars).")
                return base64_audio, False
            else:
                logger.error("Generated TTS audio file is empty or missing.")
                return None, True
        except Exception as e:
            logger.error(f"Error during TTS audio synthesis: {e}. Falling back to browser speech.")
            return None, True

tts = TTS()
