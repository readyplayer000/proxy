import numpy as np
import json
import sqlite3
from typing import Optional, List
from core.logger import get_logger
from core.db import db

logger = get_logger("antigravity.speaker_auth")

SIMILARITY_THRESHOLD = 0.88  # Cosine similarity cutoff for voice verification
SAMPLE_RATE = 16000
WINDOW_SIZE = 512
HOP_SIZE = 256

def compute_spectral_signature(audio_data: np.ndarray) -> np.ndarray:
    """
    Computes an average spectral signature representing vocal tract resonances.
    Splits the audio into overlapping frames, applies a Hanning window,
    takes the Real FFT, and averages the log magnitude spectrogram.
    """
    if len(audio_data) < WINDOW_SIZE:
        # Pad with zeros if too short
        audio_data = np.pad(audio_data, (0, WINDOW_SIZE - len(audio_data)), 'constant')
    
    # Hann window
    window = np.hanning(WINDOW_SIZE)
    
    # Overlapping frames
    num_frames = (len(audio_data) - WINDOW_SIZE) // HOP_SIZE + 1
    fft_frames = []
    
    for i in range(num_frames):
        start = i * HOP_SIZE
        end = start + WINDOW_SIZE
        frame = audio_data[start:end] * window
        
        # Real FFT magnitude
        fft_mag = np.abs(np.fft.rfft(frame))
        # Log scaling to mimic human hearing amplitude sensitivity
        log_mag = np.log10(fft_mag + 1e-5)
        fft_frames.append(log_mag)
        
    # Average spectral signature across all frames
    avg_signature = np.mean(fft_frames, axis=0)
    
    # Subtract mean to normalize amplitude level differences
    avg_signature = avg_signature - np.mean(avg_signature)
    
    return avg_signature

def save_voice_profile(signature: np.ndarray):
    """
    Saves the enrolled voice template signature as a JSON list in SQLite database.
    """
    sig_list = signature.tolist()
    sig_str = json.dumps(sig_list)
    db.set_setting("enrolled_voice_signature", sig_str)
    logger.info("Enrolled user voice signature saved successfully to database profiles.")

def get_voice_profile() -> Optional[np.ndarray]:
    """
    Retrieves the enrolled voice template from the SQLite database.
    """
    # Check if security lock is enabled
    is_locked = db.get_setting("security_lock_enabled", "true").lower() == "true"
    if not is_locked:
        logger.info("Voice biometric security lock is disabled by settings.")
        return None

    sig_str = db.get_setting("enrolled_voice_signature", None)
    if sig_str:
        try:
            sig_list = json.loads(sig_str)
            return np.array(sig_list, dtype=np.float32)
        except Exception as e:
            logger.error(f"Failed to decode voice signature profile: {e}")
    return None

def verify_speaker(audio_data: np.ndarray) -> bool:
    """
    Compares the input audio's spectral signature against the enrolled user signature.
    Returns True if cosine similarity is above the verification threshold.
    """
    enrolled_sig = get_voice_profile()
    if enrolled_sig is None:
        logger.warning("No voice profile enrolled. Verification skipped (accepting all voices).")
        return True

    # Compute signature of current input
    input_sig = compute_spectral_signature(audio_data)
    
    # Compute Cosine Similarity
    dot_product = np.dot(enrolled_sig, input_sig)
    norm_enrolled = np.linalg.norm(enrolled_sig)
    norm_input = np.linalg.norm(input_sig)
    
    if norm_enrolled == 0 or norm_input == 0:
        return False
        
    similarity = dot_product / (norm_enrolled * norm_input)
    logger.info(f"Speaker Verification - Cosine Similarity Score: {similarity:.4f} (Threshold: {SIMILARITY_THRESHOLD})")
    
    return similarity >= SIMILARITY_THRESHOLD
