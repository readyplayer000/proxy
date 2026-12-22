import { io, Socket } from 'socket.io-client';

// Determine backend URL (fallback to same host on port 8000)
const BACKEND_URL = (import.meta as any).env?.VITE_BACKEND_URL || `${window.location.protocol}//${window.location.hostname}:8000`;

export let socket: Socket;

export function playBase64Audio(base64Data: string) {
  try {
    const audio = new Audio(`data:audio/wav;base64,${base64Data}`);
    audio.play().catch(err => {
      console.warn("Audio autoplay blocked or failed. User interaction might be required first.", err);
    });
  } catch (error) {
    console.error("Failed to construct audio element:", error);
  }
}

export function speakBrowser(text: string) {
  if ('speechSynthesis' in window) {
    // Cancel any active speech first
    window.speechSynthesis.cancel();
    
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 1.0;
    utterance.volume = 1.0;
    
    // Check if Hindi characters exist in text
    const containsHindi = /[\u0900-\u097F]/.test(text);
    
    // Find a nice native voice
    const voices = window.speechSynthesis.getVoices();
    let defaultVoice;
    if (containsHindi) {
      utterance.lang = 'hi-IN';
      defaultVoice = voices.find(v => v.lang.startsWith('hi')) || 
                     voices.find(v => v.lang.includes('IN')) || 
                     voices[0];
    } else {
      defaultVoice = voices.find(v => v.lang.startsWith('en') && v.name.includes('Google')) ||
                     voices.find(v => v.lang.startsWith('en')) || 
                     voices[0];
    }
    if (defaultVoice) {
      utterance.voice = defaultVoice;
    }
    
    window.speechSynthesis.speak(utterance);
  } else {
    console.warn("SpeechSynthesis is not supported in this browser.");
  }
}

interface SocketCallbacks {
  onStatusUpdate: (data: any) => void;
  onPlaySpeech: (data: any) => void;
  onRawSpeech?: (data: any) => void;
  onRawSpeechPartial?: (data: any) => void;
  onSpeechChunk?: (data: any) => void;
  onOpenWebUrl?: (data: any) => void;
}

export function initSockets(callbacks: SocketCallbacks) {
  console.log(`Initializing Socket.IO connection to backend: ${BACKEND_URL}`);
  
  socket = io(BACKEND_URL, {
    query: { client_type: 'ui' },
    transports: ['websocket', 'polling']
  });

  socket.on('connect', () => {
    console.log(`Connected to websocket server: ${socket.id}`);
  });

  socket.on('disconnect', () => {
    console.log('Disconnected from websocket server');
  });

  socket.on('status_update', (data: any) => {
    console.log('Status update received:', data);
    callbacks.onStatusUpdate(data);
  });

  socket.on('raw_speech_captured', (data: any) => {
    console.log('Raw speech received:', data);
    if (callbacks.onRawSpeech) {
      callbacks.onRawSpeech(data);
    }
  });

  socket.on('raw_speech_partial', (data: any) => {
    console.log('Raw speech partial received:', data);
    if (callbacks.onRawSpeechPartial) {
      callbacks.onRawSpeechPartial(data);
    }
  });

  socket.on('speech_chunk', (data: any) => {
    console.debug('Speech chunk received:', data);
    if (callbacks.onSpeechChunk) {
      callbacks.onSpeechChunk(data);
    }
  });

  socket.on('play_speech', (data: any) => {
    console.log('Play speech instruction received:', data);
    callbacks.onPlaySpeech(data);
    
    if (data.fallback) {
      speakBrowser(data.text);
    } else if (data.audio) {
      playBase64Audio(data.audio);
    }
  });

  socket.on('open_web_url', (data: any) => {
    console.log('Open web URL received:', data);
    if (callbacks.onOpenWebUrl) {
      callbacks.onOpenWebUrl(data);
    }
  });

  // Ensure speech synthesis voices are pre-loaded
  if ('speechSynthesis' in window) {
    window.speechSynthesis.getVoices();
  }

  return socket;
}

export function sendCommand(command: string) {
  if (socket && socket.connected) {
    console.log(`Sending command: '${command}'`);
    socket.emit('ui_command', { command });
  } else {
    console.error("Socket not connected, cannot send command.");
  }
}

export function saveSetting(key: string, value: any) {
  if (socket && socket.connected) {
    console.log(`Saving setting: ${key}=${value}`);
    socket.emit('save_setting', { key, value });
  } else {
    console.error("Socket not connected, cannot save setting.");
  }
}

export function sendMuteState(muted: boolean) {
  if (socket && socket.connected) {
    console.log(`Sending mic mute state: ${muted}`);
    socket.emit('set_mic_muted', { muted });
  } else {
    console.warn("Socket not connected, mic mute state cached locally.");
  }
}

export function sendCancelCommand(id?: number) {
  if (socket && socket.connected) {
    console.log(`Sending cancel command for id: ${id}`);
    socket.emit('cancel_command', { id });
  } else {
    console.warn("Socket not connected, cannot emit cancel command.");
  }
}

