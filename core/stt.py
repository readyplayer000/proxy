import os
import json
import sys
import zipfile
import urllib.request
from typing import Optional, Callable
import numpy as np
from core.logger import get_logger

logger = get_logger("antigravity.stt")

# Buffer parameters
SAMPLE_RATE = 16000
BUFFER_SECONDS = 2.5
BUFFER_SIZE = int(SAMPLE_RATE * BUFFER_SECONDS)

def download_vosk_model(model_path: str):
    """
    Downloads the small English Vosk model (~40MB) and extracts it.
    """
    parent_dir = os.path.dirname(model_path)
    os.makedirs(parent_dir, exist_ok=True)
    
    zip_path = os.path.join(parent_dir, "vosk-model.zip")
    url = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
    
    logger.info("Vosk speech model not found. Downloading offline English model (40MB) from Alphacephei...")
    
    try:
        # Download with simple progress indicator
        urllib.request.urlretrieve(url, zip_path)
        logger.info("Download completed. Extracting model archive...")
        
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(parent_dir)
            
        os.remove(zip_path)
        logger.info(f"Vosk model successfully extracted to {model_path}.")
    except Exception as e:
        logger.error(f"Failed to download and extract Vosk model: {e}")
        if os.path.exists(zip_path):
            try:
                os.remove(zip_path)
            except OSError:
                pass

class STT:
    def __init__(self, model_path: str = "models/vosk-model-small-en-us-0.15"):
        self.model_path = model_path
        self.model = None
        self.rec = None
        self._initialized = False
        
        # Rolling ring buffer to save the last 2.5 seconds of raw audio for biometric verification
        self.audio_buffer = np.zeros(BUFFER_SIZE, dtype=np.float32)
        self.is_muted = False
        
        self.init_model()

    def set_muted(self, muted: bool):
        self.is_muted = muted
        logger.info(f"STT Microphone mute state updated: is_muted={self.is_muted}")

    def init_model(self):
        if os.getenv("USE_MOCK_SERVICES", "false").lower() == "true":
            logger.info("Running in Mock Mode. Vosk speech-to-text initialization skipped.")
            return

        if not os.path.exists(self.model_path):
            download_vosk_model(self.model_path)

        if not os.path.exists(self.model_path):
            logger.warning(
                f"Vosk model path '{self.model_path}' does not exist.\n"
                "Please run with mock mode or ensure model is extracted to models/."
            )
            return

        try:
            from vosk import Model, KaldiRecognizer
            logger.info(f"Loading Vosk model from '{self.model_path}'...")
            self.model = Model(self.model_path)
            
            self.rec = KaldiRecognizer(self.model, SAMPLE_RATE)
            self._initialized = True
            logger.info("Vosk speech-to-text successfully initialized with full English vocabulary.")
        except Exception as e:
            logger.error(f"Error initializing Vosk: {e}. Running in text-fallback mode.")

    def get_buffered_audio(self) -> np.ndarray:
        """
        Returns the last 2.5 seconds of audio frames for speaker verification.
        """
        return np.copy(self.audio_buffer)

    def listen_microphone_loop(self, on_speech_finalized: Callable[[str, np.ndarray], None], on_speech_partial: Optional[Callable[[str], None]] = None):
        """
        Locks the current thread, opening the default Windows recording device,
        feeding raw audio chunks to Vosk, updating the rolling ring buffer,
        and calling the callback function when a phrase is transcribed.
        """
        if not self._initialized or not self.rec:
            logger.warning("Vosk STT is not initialized. Continuous microphone listening disabled.")
            return

        import sounddevice as sd

        def audio_callback(indata, frames, time_info, status):
            if self.is_muted:
                return

            if status:
                logger.warning(f"Sounddevice callback status warning: {status}")
                
            # Convert raw int16 PCM bytes to numpy float32 for speaker verification buffer
            pcm_data = np.frombuffer(indata, dtype=np.int16)
            float_data = pcm_data.astype(np.float32) / 32768.0
            
            # Roll buffer and append new frames
            num_samples = len(float_data)
            self.audio_buffer = np.roll(self.audio_buffer, -num_samples)
            self.audio_buffer[-num_samples:] = float_data
            
            # Feed raw bytes to Vosk
            data_bytes = bytes(indata)
            if self.rec.AcceptWaveform(data_bytes):
                result = json.loads(self.rec.Result())
                phrase = result.get("text", "").strip()
                if phrase:
                    # Retrieve a copy of the audio buffer representing the spoken wake phrase
                    captured_audio = self.get_buffered_audio()
                    on_speech_finalized(phrase, captured_audio)
            else:
                if on_speech_partial and self.rec:
                    try:
                        partial_result = json.loads(self.rec.PartialResult())
                        partial_phrase = partial_result.get("partial", "").strip()
                        if partial_phrase:
                            on_speech_partial(partial_phrase)
                    except Exception as e:
                        logger.error(f"Error parsing Vosk partial result: {e}")

        # Open raw audio input stream: 16kHz, 16-bit mono
        try:
            with sd.RawInputStream(
                samplerate=SAMPLE_RATE, 
                blocksize=2000, 
                dtype='int16', 
                channels=1, 
                callback=audio_callback
            ):
                logger.info("Local default Windows microphone activated. Continuous Alexa-style background listening online...")
                while True:
                    sd.sleep(1000)
        except Exception as e:
            logger.error(f"Failed to open microphone input stream: {e}")
            raise e

stt = STT()
