import sys
import os
import time
import numpy as np

# Ensure root folder is in path so we can import core modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dotenv import load_dotenv
load_dotenv()

import sounddevice as sd
from core.speaker_auth import compute_spectral_signature, save_voice_profile, SIMILARITY_THRESHOLD
from core.db import db

SAMPLE_RATE = 16000
DURATION = 2.0  # seconds to record each take
WAKE_WORD = os.getenv("APEX_WAKE_WORD", "proxy").upper()

def record_take(take_num: int) -> np.ndarray:
    print(f"\n[TAKE {take_num}/3] Prepare to speak...")
    time.sleep(1.0)
    print(f">>> SPEAK NOW: 'Hey {WAKE_WORD.title()}'")
    
    # Record mono float32 audio
    audio = sd.rec(int(DURATION * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype='float32')
    sd.wait()  # Wait until the recording is finished
    print("Recording finished. Processing...")
    
    # Flatten array
    return audio.flatten()

def main():
    print("==================================================")
    print(f"         {WAKE_WORD} VOICE PROFILE ENROLLMENT        ")
    print("==================================================")
    print("This script will enroll your unique voice signature.")
    print("Please ensure you are in a quiet room.")
    input("\nPress ENTER when you are ready to start recording...")

    signatures = []
    
    for i in range(1, 4):
        success = False
        while not success:
            try:
                audio = record_take(i)
                # Check amplitude to verify they actually spoke
                max_amp = np.max(np.abs(audio))
                if max_amp < 0.02:
                    print("WARNING: Audio level too quiet! Please speak closer to the mic or louder.")
                    retry = input("Press ENTER to try this take again (or 'q' to quit): ").strip().lower()
                    if retry == 'q':
                        sys.exit(0)
                    continue
                
                sig = compute_spectral_signature(audio)
                signatures.append(sig)
                success = True
            except Exception as e:
                print(f"Error during audio recording: {e}")
                print("Make sure your default Windows microphone is plugged in and accessible.")
                sys.exit(1)

    print("\nVerifying consistency of recordings...")
    
    # Calculate similarity between takes
    sim_12 = np.dot(signatures[0], signatures[1]) / (np.linalg.norm(signatures[0]) * np.linalg.norm(signatures[1]))
    sim_23 = np.dot(signatures[1], signatures[2]) / (np.linalg.norm(signatures[1]) * np.linalg.norm(signatures[2]))
    sim_13 = np.dot(signatures[0], signatures[2]) / (np.linalg.norm(signatures[0]) * np.linalg.norm(signatures[2]))
    
    print(f"Take 1 vs Take 2 Similarity: {sim_12:.4f}")
    print(f"Take 2 vs Take 3 Similarity: {sim_23:.4f}")
    print(f"Take 1 vs Take 3 Similarity: {sim_13:.4f}")
    
    avg_similarity = (sim_12 + sim_23 + sim_13) / 3.0
    
    # We require a consistency check so they didn't say random things
    if avg_similarity < 0.80:
        print("\nERROR: Recordings were inconsistent. Did you say the exact same phrase 'Hey Antigravity'?")
        print("Please rerun this script and speak clearly and uniformly.")
        sys.exit(1)
        
    print("\nRecordings verified! Compiling master voice signature profile...")
    master_signature = np.mean(signatures, axis=0)
    
    # Save signature to SQLite database
    save_voice_profile(master_signature)
    
    print("\nEnrollment successful! The assistant will now respond ONLY to your voice.")
    print("==================================================")

if __name__ == "__main__":
    main()
