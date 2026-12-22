import React, { useState, useEffect, useRef, Suspense } from 'react';
import { Canvas } from '@react-three/fiber';
import { 
  Play, Pause, SkipForward, Activity, 
  Clock, Bell, Trash2, Mic, MicOff, Settings, 
  Home, ShoppingBag, Search, MessageSquare, ChevronRight,
  MapPin, Cpu, RefreshCw, Layers, Eye, Video, Camera, X, Plus
} from 'lucide-react';
import Panel from './components/Panel.tsx';
import { initSockets, sendCommand, saveSetting, sendMuteState, sendCancelCommand } from './sockets.ts';

const BACKEND_URL = (import.meta as any).env?.VITE_BACKEND_URL || `${window.location.protocol}//${window.location.hostname}:8000`;

interface HistoryItem {
  id: number;
  command: string;
  intent: string;
  status: string;
  timestamp: string;
  response?: string;
}

interface ActiveItem {
  id: number;
  label?: string;
  message?: string;
  trigger_time: string;
  type: 'alarm' | 'reminder';
}

interface TypewriterProps {
  text: string;
  speed?: number;
  onComplete?: () => void;
}

// Word-by-word streaming typing effect component
const Typewriter: React.FC<TypewriterProps> = ({ text, speed = 80, onComplete }) => {
  const [displayedText, setDisplayedText] = useState("");
  
  useEffect(() => {
    if (!text) {
      if (onComplete) onComplete();
      return;
    }
    
    const words = text.split(" ");
    let currentIdx = 0;
    setDisplayedText("");
    
    const interval = setInterval(() => {
      if (currentIdx < words.length) {
        setDisplayedText(prev => prev + (prev ? " " : "") + words[currentIdx]);
        currentIdx++;
      } else {
        clearInterval(interval);
        if (onComplete) onComplete();
      }
    }, speed);
    
    return () => clearInterval(interval);
  }, [text, speed]);
  
  return <span>{displayedText}</span>;
};

export const App: React.FC = () => {
  const [activeSkill, setActiveSkill] = useState<string>('core');
  const [statusEvent, setStatusEvent] = useState<string>('idle');
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [inputValue, setInputValue] = useState<string>('');
  
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [activeAlarms, setActiveAlarms] = useState<ActiveItem[]>([]);
  
  // Tab states to simulate a full premium dashboard
  const [activeTab, setActiveTab] = useState<string>('dashboard');
  
  // Media Playback State
  const [nowPlaying, setNowPlaying] = useState<{ song: string; artist: string; albumArt: string; duration: number } | null>(null);

  // Voice recording state
  const [isRecording, setIsRecording] = useState<boolean>(false);
  const [activePopup, setActivePopup] = useState<{ command: string; response?: string; status: string } | null>(null);
  const [liveTranscript, setLiveTranscript] = useState<string | null>(null);
  const [isPartialSpeech, setIsPartialSpeech] = useState<boolean>(false);
  const [streamingResponse, setStreamingResponse] = useState<string>('');
  const recognitionRef = useRef<any>(null);
  const liveTranscriptTimeoutRef = useRef<any>(null);
  const recognitionTimeoutRef = useRef<any>(null);

  // Agent response typing status for sync animation
  const [isAgentTyping, setIsAgentTyping] = useState<boolean>(false);

  // Live Telemetry states (CPU, RAM, Network)
  const [cpuPoints, setCpuPoints] = useState<number[]>([15, 22, 28, 20, 32, 26, 38, 45, 36, 42, 50, 48, 55, 52, 60, 58, 65, 62, 70, 68]);
  const [cpuLoad, setCpuLoad] = useState<number>(45);
  const [ramLoad, setRamLoad] = useState<number>(62);
  const [netLoad, setNetLoad] = useState<number>(128); // KB/s

  // Dynamic SVG Waveform Oscilloscope points
  const [wavePath1, setWavePath1] = useState("M 70 100 Q 100 100 130 100");
  const [wavePath2, setWavePath2] = useState("M 70 100 Q 100 100 130 100");
  const [wavePath3, setWavePath3] = useState("M 70 100 Q 100 100 130 100");

  // Determine if the visualizer should pulse (either computing or typing the words)
  const activeVisualizer = isProcessing || isAgentTyping;

  // Gesture & Webcam Tracking states
  const [isWebcamActive, setIsWebcamActive] = useState<boolean>(false);
  const [motionCoords, setMotionCoords] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const prevFrameRef = useRef<ImageData | null>(null);

  // Vision Screen Scanner states
  const [isScanning, setIsScanning] = useState<boolean>(false);
  const [scannedImage, setScannedImage] = useState<string | null>(null);
  const [scanResult, setScanResult] = useState<string>('');

  // Extended Advanced Features states
  const [activeTheme, setActiveTheme] = useState<'steel' | 'matrix' | 'cyber' | 'nebula'>('steel');
  const [language, setLanguage] = useState<'en' | 'hi'>('en');
  const [uptime, setUptime] = useState<number>(0);
  const [showIntro, setShowIntro] = useState<boolean>(true);
  const [newsList, setNewsList] = useState<Array<{ title: string; url: string }>>([
    { title: "Proxy Core initialized successfully", url: "#" },
    { title: "Matrix control interface online", url: "#" }
  ]);
  const [stocksList, setStocksList] = useState<Array<{ symbol: string; name: string; price: number; change: number }>>(() => {
    try {
      const saved = localStorage.getItem('proxy_stocks');
      if (saved) return JSON.parse(saved);
    } catch (e) {}
    return [
      { symbol: "WAAREEENER", name: "Waaree Energies Ltd", price: 2717.00, change: 2.11 },
      { symbol: "RELIANCE", name: "Reliance Industries Ltd", price: 1334.80, change: 0.45 },
      { symbol: "TCS", name: "Tata Consultancy Services", price: 2452.70, change: -0.65 },
      { symbol: "INFY", name: "Infosys Ltd", price: 1175.10, change: 1.12 },
      { symbol: "TATAMOTORS", name: "Tata Motors Ltd", price: 685.40, change: 1.85 }
    ];
  });
  const [showAddStock, setShowAddStock] = useState<boolean>(false);
  const [newStockSymbol, setNewStockSymbol] = useState<string>('');
  const [newStockPrice, setNewStockPrice] = useState<string>('');
  
  // Live Indian Stock Search States
  const [stockSearchQuery, setStockSearchQuery] = useState<string>('');
  const [stockSearchResults, setStockSearchResults] = useState<Array<{ symbol: string; name: string; price: number; change: number }>>([]);
  const [isSearchingStocks, setIsSearchingStocks] = useState<boolean>(false);

  // User-defined Cell & Layout Size Customization States
  const [colWidthLeft, setColWidthLeft] = useState<number>(() => {
    return parseInt(localStorage.getItem('layout_col_left') || '280');
  });
  const [colWidthRight, setColWidthRight] = useState<number>(() => {
    return parseInt(localStorage.getItem('layout_col_right') || '220');
  });
  const [visualizerSize, setVisualizerSize] = useState<number>(() => {
    return parseInt(localStorage.getItem('layout_visualizer_size') || '340');
  });
  const [bottomGridHeight, setBottomGridHeight] = useState<number>(() => {
    return parseInt(localStorage.getItem('layout_bottom_height') || '140');
  });
  const [showLayoutCustomizer, setShowLayoutCustomizer] = useState<boolean>(false);

  const saveLayoutConfig = (left: number, right: number, viz: number, bottom: number) => {
    setColWidthLeft(left);
    setColWidthRight(right);
    setVisualizerSize(viz);
    setBottomGridHeight(bottom);
    localStorage.setItem('layout_col_left', left.toString());
    localStorage.setItem('layout_col_right', right.toString());
    localStorage.setItem('layout_visualizer_size', viz.toString());
    localStorage.setItem('layout_bottom_height', bottom.toString());
  };

  const saveStocks = (newList: Array<{ symbol: string; name: string; price: number; change: number }>) => {
    setStocksList(newList);
    try {
      localStorage.setItem('proxy_stocks', JSON.stringify(newList));
    } catch (e) {}
  };

  const handleStockSearch = async (query: string) => {
    setStockSearchQuery(query);
    if (!query.trim()) {
      setStockSearchResults([]);
      return;
    }
    setIsSearchingStocks(true);
    try {
      const res = await fetch(`${BACKEND_URL}/api/stocks/search?q=${encodeURIComponent(query)}`);
      if (res.ok) {
        const data = await res.json();
        setStockSearchResults(data.results || []);
      }
    } catch (e) {
      console.error("Error searching stocks:", e);
    } finally {
      setIsSearchingStocks(false);
    }
  };

  const handleAddStock = () => {
    if (!newStockSymbol.trim()) return;
    const sym = newStockSymbol.trim().toUpperCase();
    const priceVal = parseFloat(newStockPrice) || 100.00;
    const newItem = {
      symbol: sym,
      name: `${sym} Asset`,
      price: priceVal,
      change: 0.00
    };
    const updated = [...stocksList.filter(s => s.symbol !== sym), newItem];
    saveStocks(updated);
    setNewStockSymbol('');
    setNewStockPrice('');
    setShowAddStock(false);
  };

  const handleDeleteStock = (sym: string) => {
    const updated = stocksList.filter(s => s.symbol !== sym);
    saveStocks(updated);
  };

  // Theme Config definitions
  const THEMES = {
    steel: {
      bgDark: '#0b0e13',
      panelBg: 'rgba(18, 24, 38, 0.65)',
      panelBorder: 'rgba(56, 189, 248, 0.2)',
      cyan: '#38bdf8',
      cyanGlow: 'rgba(56, 189, 248, 0.4)',
      accentBlue: '#2563eb',
      success: '#10b981',
      warning: '#f59e0b',
      error: '#ef4444',
      textPrimary: '#f8fafc',
      textSecondary: '#94a3b8'
    },
    matrix: {
      bgDark: '#040b04',
      panelBg: 'rgba(6, 20, 10, 0.75)',
      panelBorder: 'rgba(34, 197, 94, 0.35)',
      cyan: '#22c55e',
      cyanGlow: 'rgba(34, 197, 94, 0.4)',
      accentBlue: '#15803d',
      success: '#22c55e',
      warning: '#eab308',
      error: '#ef4444',
      textPrimary: '#f0fdf4',
      textSecondary: '#86efac'
    },
    cyber: {
      bgDark: '#0f0514',
      panelBg: 'rgba(25, 10, 35, 0.65)',
      panelBorder: 'rgba(236, 72, 153, 0.35)',
      cyan: '#ec4899',
      cyanGlow: 'rgba(236, 72, 153, 0.4)',
      accentBlue: '#a855f7',
      success: '#10b981',
      warning: '#f97316',
      error: '#ef4444',
      textPrimary: '#fdf2f8',
      textSecondary: '#f472b6'
    },
    nebula: {
      bgDark: '#090514',
      panelBg: 'rgba(15, 12, 35, 0.65)',
      panelBorder: 'rgba(139, 92, 246, 0.35)',
      cyan: '#8b5cf6',
      cyanGlow: 'rgba(139, 92, 246, 0.4)',
      accentBlue: '#6366f1',
      success: '#06b6d4',
      warning: '#eab308',
      error: '#ef4444',
      textPrimary: '#faf5ff',
      textSecondary: '#c084fc'
    }
  };

  // Uptime, Intro, and Stocks interval loop hooks
  useEffect(() => {
    // Uptime counter
    const uptimeTimer = setInterval(() => {
      setUptime(prev => prev + 1);
    }, 1000);

    // Fade out boot intro
    const introTimer = setTimeout(() => {
      setShowIntro(false);
    }, 3500);

    // Simulate Stock Market changes
    const stocksTimer = setInterval(() => {
      setStocksList(prev => prev.map(stock => {
        const delta = (Math.random() - 0.48) * 0.6;
        const newPrice = Math.max(10.0, roundVal(stock.price + delta, 2));
        const newChange = roundVal(stock.change + delta * 0.1, 2);
        return { ...stock, price: newPrice, change: newChange };
      }));
    }, 4000);

    const roundVal = (num: number, dec: number) => {
      const mult = Math.pow(10, dec);
      return Math.round(num * mult) / mult;
    };

    return () => {
      clearInterval(uptimeTimer);
      clearTimeout(introTimer);
      clearInterval(stocksTimer);
    };
  }, []);

  // Theme transitions
  useEffect(() => {
    const theme = THEMES[activeTheme];
    const root = document.documentElement;
    root.style.setProperty('--color-bg-dark', theme.bgDark);
    root.style.setProperty('--color-panel-bg', theme.panelBg);
    root.style.setProperty('--color-panel-border', theme.panelBorder);
    root.style.setProperty('--color-cyan', theme.cyan);
    root.style.setProperty('--color-cyan-glow', theme.cyanGlow);
    root.style.setProperty('--color-accent-blue', theme.accentBlue);
    root.style.setProperty('--color-success', theme.success);
    root.style.setProperty('--color-warning', theme.warning);
    root.style.setProperty('--color-error', theme.error);
    root.style.setProperty('--color-text-primary', theme.textPrimary);
    root.style.setProperty('--color-text-secondary', theme.textSecondary);
  }, [activeTheme]);

  useEffect(() => {
    let animationFrameId: number;
    let stream: MediaStream | null = null;
    const width = 160;
    const height = 120;

    const startWebcam = async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { width, height } });
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.play().catch(err => console.error("Webcam play blocked", err));
        }
        
        const tick = () => {
          if (!isWebcamActive) return;
          detectMotion();
          animationFrameId = requestAnimationFrame(tick);
        };
        animationFrameId = requestAnimationFrame(tick);
      } catch (err) {
        console.error("Webcam access denied or error:", err);
        setIsWebcamActive(false);
      }
    };

    const detectMotion = () => {
      if (!videoRef.current || !canvasRef.current) return;
      const ctx = canvasRef.current.getContext('2d');
      if (!ctx) return;

      try {
        ctx.drawImage(videoRef.current, 0, 0, width, height);
        const currentFrame = ctx.getImageData(0, 0, width, height);

        if (prevFrameRef.current) {
          let sumX = 0;
          let sumY = 0;
          let count = 0;

          // Process pixels in a grid to calculate average changed pixel location (center of motion)
          for (let i = 0; i < currentFrame.data.length; i += 16) {
            const rDiff = Math.abs(currentFrame.data[i] - prevFrameRef.current.data[i]);
            const gDiff = Math.abs(currentFrame.data[i + 1] - prevFrameRef.current.data[i + 1]);
            const bDiff = Math.abs(currentFrame.data[i + 2] - prevFrameRef.current.data[i + 2]);

            if (rDiff + gDiff + bDiff > 90) { // Threshold
              const pixelIdx = i / 4;
              const x = pixelIdx % width;
              const y = Math.floor(pixelIdx / width);
              sumX += x;
              sumY += y;
              count++;
            }
          }

          if (count > 40) {
            const avgX = sumX / count;
            const avgY = sumY / count;
            // Map avgX and avgY coordinates to rotation angles [-0.5 to 0.5]
            const normX = (avgX / width) - 0.5; // -0.5 to 0.5
            const normY = (avgY / height) - 0.5; // -0.5 to 0.5
            
            // Apply smoothing/lerping to avoid jitter
            setMotionCoords(prev => ({
              x: prev.x * 0.85 + normX * 2.0 * 0.15,
              y: prev.y * 0.85 + normY * 2.0 * 0.15
            }));
          }
        }
        prevFrameRef.current = currentFrame;
      } catch (e) {
        // Handle cross-origin or other errors
      }
    };

    if (isWebcamActive) {
      startWebcam();
    } else {
      setMotionCoords({ x: 0, y: 0 });
      prevFrameRef.current = null;
    }

    return () => {
      if (animationFrameId) {
        cancelAnimationFrame(animationFrameId);
      }
      if (stream) {
        stream.getTracks().forEach(track => track.stop());
      }
    };
  }, [isWebcamActive]);

  useEffect(() => {
    document.body.style.backgroundImage = `url('${BACKEND_URL}/api/wallpaper')`;

    // Enable background wake-word microphone listening by default
    sendMuteState(false);
    
    // 1. Initialize Sockets and bind callbacks
    initSockets({
      onStatusUpdate: (data: any) => {
        const { event, skill, message, data: payload } = data;
        
        setActiveSkill(skill);
        setStatusEvent(event);
        setIsProcessing(event !== 'completed' && event !== 'idle' && event !== 'alarm_triggered' && event !== 'reminder_triggered');

        // Manage HUD Popup state
        const cmdText = payload?.command || message;
        if (cmdText) {
          const isFinished = event === 'completed' || event === 'error' || event === 'gemini_response' || event === 'alarm_triggered' || event === 'reminder_triggered' || event === 'weather_loaded';
          
          if (event === 'started' || event === 'processing' || event === 'system_executing' || event === 'workflow_started') {
            setStreamingResponse('');
            setActivePopup({
              command: cmdText,
              status: 'processing'
            });
          } else if (isFinished) {
            setActivePopup(prev => {
              const currentCommand = prev?.command || cmdText;
              const responseText = payload?.response || message;
              return {
                command: currentCommand,
                status: event === 'error' ? 'error' : 'completed',
                response: responseText
              };
            });
            // Auto dismiss the completed HUD popup after 8 seconds
            setTimeout(() => {
              setActivePopup(prev => {
                if (prev && prev.status !== 'processing') {
                  return null;
                }
                return prev;
              });
            }, 8000);
          }
        }

        // Handle specific skill status events to update layout details
        if (event === 'screenshot_taken') {
          setIsScanning(true);
          setScanResult(payload.description);
          setScannedImage(`${BACKEND_URL}/api/screenshot?t=${Date.now()}`);
          setTimeout(() => {
            setIsScanning(false);
          }, 3000);
        } else if (event === 'alarm_set') {
          const alarmItem: ActiveItem = {
            id: payload.id,
            label: payload.label,
            trigger_time: payload.trigger_time,
            type: 'alarm'
          };
          setActiveAlarms(prev => [...prev, alarmItem]);
        } else if (event === 'reminder_set') {
          const reminderItem: ActiveItem = {
            id: payload.id,
            message: payload.message,
            trigger_time: payload.trigger_time,
            type: 'reminder'
          };
          setActiveAlarms(prev => [...prev, reminderItem]);
        } else if (event === 'alarm_triggered' || event === 'reminder_triggered') {
          // Remove triggered items
          setActiveAlarms(prev => prev.filter(item => item.id !== payload.id));
        } else if (event === 'news_loaded') {
          if (payload?.news) {
            setNewsList(payload.news);
          }
        } else if (event === 'stocks_loaded') {
          if (payload) {
            setStocksList(prev => prev.map(stock => {
              if (stock.symbol === payload.symbol) {
                return { ...stock, price: payload.price, change: payload.change };
              }
              return stock;
            }));
          }
        } else if (event === 'music_playing') {
          setNowPlaying({
            song: payload.song,
            artist: payload.artist,
            albumArt: payload.album_art,
            duration: payload.duration
          });
        } else if (event === 'music_skipped') {
          setNowPlaying(null);
        }

        // Add to logs / history sidebar
        setHistory(prev => {
          const cmdText = payload?.command || (event === 'started' ? message.replace(/^Processing:\s*'|'\.\.\.$/g, '') : undefined);
          
          if (event === 'started') {
            const cleanCmd = cmdText || message;
            
            // Check if there is a very recent voice capture item matching this command, and merge it!
            const recentVoiceIdx = prev.findIndex(h => 
              h.intent === 'voice_capture' && 
              (cleanCmd.toLowerCase().includes(h.command.toLowerCase()) || h.command.toLowerCase().includes(cleanCmd.toLowerCase()))
            );
            
            if (recentVoiceIdx !== -1) {
              const updated = [...prev];
              updated[recentVoiceIdx] = {
                ...updated[recentVoiceIdx],
                command: cleanCmd,
                intent: skill,
                status: 'processing'
              };
              return updated;
            }

            // Prevent duplicate starts
            if (prev.some(h => h.command === cleanCmd && h.status === 'processing')) {
              return prev;
            }
            
            const newItem: HistoryItem = {
              id: Date.now(),
              command: cleanCmd,
              intent: skill,
              status: 'processing',
              timestamp: new Date().toLocaleTimeString()
            };
            return [newItem, ...prev].slice(0, 15);
          }
          
          const isFinished = event === 'completed' || event === 'error' || event === 'gemini_response' || event === 'alarm_triggered' || event === 'reminder_triggered' || event === 'weather_loaded';
          if (isFinished) {
            const responseText = payload?.response || message;
            const targetCmd = payload?.command;
            
            // Find target index to update
            let matchIdx = -1;
            if (targetCmd) {
              matchIdx = prev.findIndex(h => h.command === targetCmd);
            } else {
              matchIdx = prev.findIndex(h => h.status === 'processing');
            }
            
            if (matchIdx !== -1) {
              const updated = [...prev];
              updated[matchIdx] = {
                ...updated[matchIdx],
                status: event === 'error' ? 'error' : 'completed',
                response: responseText
              };
              
              // Enable typewriter status flag
              setIsAgentTyping(true);
              return updated;
            } else {
              // Direct insertion if start was missed
              const cleanCmd = targetCmd || "Hey Proxy Command";
              const newItem: HistoryItem = {
                id: Date.now(),
                command: cleanCmd,
                intent: skill,
                status: event === 'error' ? 'error' : 'completed',
                timestamp: new Date().toLocaleTimeString(),
                response: responseText
              };
              setIsAgentTyping(true);
              return [newItem, ...prev].slice(0, 15);
            }
          }
          
          return prev;
        });
      },
      
      onPlaySpeech: (data: any) => {
        console.log("Playing Speech Text:", data.text);
      },

      onRawSpeech: (data: any) => {
        setLiveTranscript(data.text);
        setIsPartialSpeech(false);
        if (liveTranscriptTimeoutRef.current) {
          clearTimeout(liveTranscriptTimeoutRef.current);
        }
        liveTranscriptTimeoutRef.current = setTimeout(() => {
          setLiveTranscript(null);
        }, 5000);

        // Append every raw capturing speech to transcription history logs
        setHistory(prev => {
          const cleanPhrase = data.text.trim();
          if (!cleanPhrase) return prev;
          
          // Deduplicate if this voice phrase is already logged
          if (prev.some(h => h.command.toLowerCase() === cleanPhrase.toLowerCase())) {
            return prev;
          }
          
          const rawVoiceItem: HistoryItem = {
            id: Date.now(),
            command: cleanPhrase,
            intent: 'voice_capture',
            status: 'completed', // Marked completed since it is a raw transcription capture
            timestamp: new Date().toLocaleTimeString()
          };
          return [rawVoiceItem, ...prev].slice(0, 15);
        });
      },

      onRawSpeechPartial: (data: any) => {
        setLiveTranscript(data.text);
        setIsPartialSpeech(true);
        if (liveTranscriptTimeoutRef.current) {
          clearTimeout(liveTranscriptTimeoutRef.current);
        }
        liveTranscriptTimeoutRef.current = setTimeout(() => {
          setLiveTranscript(null);
          setIsPartialSpeech(false);
        }, 4000);
      },

      onSpeechChunk: (data: any) => {
        setStreamingResponse(prev => prev + data.text);
        setIsAgentTyping(true);
      },
      
      onOpenWebUrl: (data: any) => {
        console.log("Opening web URL in active browser window:", data.url);
        try {
          window.open(data.url, '_blank');
        } catch (e) {
          console.warn("Browser window.open failed:", e);
        }
        setActivePopup({
          command: `Opening ${data.title || 'Web Service'}...`,
          status: 'completed',
          response: `${data.url}`
        });
      }
    });

    // 2. Initialize browser SpeechRecognition if supported
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (SpeechRecognition) {
      const rec = new SpeechRecognition();
      rec.continuous = true; // Continuous listening to prevent early cut-offs
      rec.interimResults = true; // Capture live updates
      rec.lang = 'en-US';

      rec.onstart = () => {
        setIsRecording(true);
        setStatusEvent('listening');
      };

      rec.onend = () => {
        setIsRecording(false);
        setStatusEvent('idle');
        if (recognitionTimeoutRef.current) clearTimeout(recognitionTimeoutRef.current);
      };

      rec.onresult = (e: any) => {
        // Ignore speech recognition while browser TTS is speaking out loud to prevent echo loops
        if (window.speechSynthesis && window.speechSynthesis.speaking) {
          return;
        }
        let accumulated = '';
        for (let i = 0; i < e.results.length; i++) {
          accumulated += e.results[i][0].transcript + ' ';
        }
        setInputValue(accumulated.trim());
      };

      rec.onerror = (e: any) => {
        console.error("Speech Recognition Error:", e);
        setIsRecording(false);
      };

      recognitionRef.current = rec;
    }
  }, []);

  // System telemetry tick interval
  useEffect(() => {
    const interval = setInterval(() => {
      // CPU fluctuations
      const nextCpu = Math.min(95, Math.max(12, Math.round(cpuLoad + (Math.random() * 16 - 8))));
      setCpuLoad(nextCpu);
      setCpuPoints(prev => [...prev.slice(1), nextCpu]);
      
      // RAM fluctuations
      setRamLoad(prev => Math.min(90, Math.max(45, Math.round(prev + (Math.random() * 2 - 1)))));
      
      // Network fluctuations
      setNetLoad(prev => Math.max(25, Math.round(prev + (Math.random() * 40 - 20))));
    }, 1200);
    return () => clearInterval(interval);
  }, [cpuLoad]);

  // SVG Concentric HUD Waveform anim loop
  useEffect(() => {
    let animId: number;
    let phase = 0;
    
    const updateOscilloscope = () => {
      phase += 0.12;
      
      // Determine wave dimensions based on current state
      const isVoiceActive = isRecording || activeVisualizer;
      const amplitude1 = isRecording ? 22 : activeVisualizer ? 14 : 3;
      const amplitude2 = isRecording ? 14 : activeVisualizer ? 20 : 2;
      const amplitude3 = isRecording ? 8 : activeVisualizer ? 10 : 4;
      
      const freq1 = isVoiceActive ? 0.32 : 0.08;
      const freq2 = isVoiceActive ? 0.22 : 0.12;
      const freq3 = isVoiceActive ? 0.44 : 0.05;
      
      // Compute sine pathways Modulated by a smooth Gaussian-like envelope
      let path1 = "M 70 100 ";
      let path2 = "M 70 100 ";
      let path3 = "M 70 100 ";
      
      for (let x = 70; x <= 130; x += 1) {
        // Bell envelope to taper waves to 0 at edges 70 and 130
        const envelope = Math.sin((x - 70) * Math.PI / 60);
        
        const y1 = 100 + Math.sin((x - 70) * freq1 + phase) * amplitude1 * envelope;
        const y2 = 100 + Math.cos((x - 70) * freq2 - phase * 0.8) * amplitude2 * envelope;
        const y3 = 100 + Math.sin((x - 70) * freq3 + phase * 1.5) * amplitude3 * envelope;
        
        path1 += `L ${x} ${y1} `;
        path2 += `L ${x} ${y2} `;
        path3 += `L ${x} ${y3} `;
      }
      
      setWavePath1(path1);
      setWavePath2(path2);
      setWavePath3(path3);
      
      animId = requestAnimationFrame(updateOscilloscope);
    };
    
    updateOscilloscope();
    return () => cancelAnimationFrame(animId);
  }, [isRecording, activeVisualizer]);

  // Compute SVG coordinates for CPU Line Graph
  const renderCpuSvgPath = () => {
    const width = 270;
    const height = 80;
    const padding = 5;
    const count = cpuPoints.length;
    
    return cpuPoints.map((val, idx) => {
      const x = padding + (idx * (width - 2 * padding)) / (count - 1);
      const y = height - padding - (val * (height - 2 * padding)) / 100;
      return `${x},${y}`;
    }).join(' ');
  };

  const renderCpuAreaPath = () => {
    const width = 270;
    const height = 80;
    const padding = 5;
    const count = cpuPoints.length;
    
    const linePoints = cpuPoints.map((val, idx) => {
      const x = padding + (idx * (width - 2 * padding)) / (count - 1);
      const y = height - padding - (val * (height - 2 * padding)) / 100;
      return `L ${x} ${y}`;
    }).join(' ');
    
    return `M ${padding} ${height - padding} ${linePoints.replace(/^L/, 'M')} L ${width - padding} ${height - padding} Z`;
  };

  const handleSend = (textOverride?: string) => {
    const queryText = textOverride || inputValue;
    if (!queryText.trim()) return;
    
    sendCommand(queryText);
    setInputValue('');
  };

  const toggleVoiceRecording = () => {
    if (isRecording) {
      if (recognitionTimeoutRef.current) clearTimeout(recognitionTimeoutRef.current);
      if (recognitionRef.current) {
        try { recognitionRef.current.stop(); } catch (e) {}
      }
      setIsRecording(false);
      sendMuteState(true);
    } else {
      setIsRecording(true);
      sendMuteState(false);
      if (recognitionRef.current) {
        try { recognitionRef.current.start(); } catch (e) {}
      }
      
      // Auto-stop browser voice recognition after 30 seconds
      recognitionTimeoutRef.current = setTimeout(() => {
        if (recognitionRef.current) {
          try { recognitionRef.current.stop(); } catch (e) {}
        }
        setIsRecording(false);
        sendMuteState(true);
      }, 30000);
    }
  };

  const cancelTranscriptCommand = (id: number) => {
    // 1. Remove from history stream list
    setHistory(prev => prev.filter(item => item.id !== id));
    
    // 2. Emit cancel_command event to backend & core daemon
    sendCancelCommand(id);
    
    // 3. Stop browser TTS if speaking
    if ('speechSynthesis' in window && window.speechSynthesis.speaking) {
      window.speechSynthesis.cancel();
    }
    
    // 4. Reset processing states
    setStreamingResponse('');
    setIsProcessing(false);
    setIsAgentTyping(false);
    setActivePopup(null);
  };

  const deleteTimer = (id: number) => {
    sendCommand(`delete timer ${id}`);
    setActiveAlarms(prev => prev.filter(item => item.id !== id));
  };

  const triggerQuickAction = (cmd: string) => {
    sendCommand(cmd);
  };

  const scanScreen = () => {
    setIsScanning(true);
    setScanResult('');
    setScannedImage(null);
    sendCommand("take screenshot");
  };

  // Concentric wave ripple animation color
  const rippleColor = activeVisualizer ? "#a855f7" : isRecording ? "#10b981" : "var(--color-cyan)";

  return (
    <div style={{ position: 'relative', width: '100vw', height: '100vh', display: 'flex', justifyContent: 'center', alignItems: 'center' }}>
      
      {/* Root Layout Container */}
      <div className="app-container">
        
        {/* Left-Side Vertical Navigation Sidebar */}
        <div className="nav-sidebar">
          <button 
            className={`nav-btn ${activeTab === 'dashboard' ? 'active' : ''}`}
            onClick={() => setActiveTab('dashboard')}
            title="Dashboard Panel"
          >
            <Home size={18} />
          </button>
          <button 
            className={`nav-btn ${activeTab === 'music' ? 'active' : ''}`}
            onClick={() => setActiveTab('music')}
            title="Music Player"
          >
            <Play size={18} />
          </button>
          <button 
            className={`nav-btn ${activeTab === 'alarms' ? 'active' : ''}`}
            onClick={() => setActiveTab('alarms')}
            title="Timers & Reminders"
          >
            <Clock size={18} />
          </button>
          <button 
            className={`nav-btn ${activeTab === 'amazon' ? 'active' : ''}`}
            onClick={() => setActiveTab('amazon')}
            title="Amazon Shopping"
          >
            <ShoppingBag size={18} />
          </button>
          <button 
            className={`nav-btn ${activeTab === 'system' ? 'active' : ''}`}
            onClick={() => setActiveTab('system')}
            title="System Diagnostics"
          >
            <Activity size={18} />
          </button>
          <button 
            className={`nav-btn ${activeTab === 'vision' ? 'active' : ''}`}
            onClick={() => setActiveTab('vision')}
            title="Vision Matrix & Gestures"
          >
            <Eye size={18} />
          </button>
          <button 
            className={`nav-btn ${activeTab === 'settings' ? 'active' : ''}`}
            onClick={() => setActiveTab('settings')}
            title="Proxy Settings"
          >
            <Settings size={18} />
          </button>
        </div>

        {/* Left Productivity Sidebar */}
        <div className="sub-panel left-productivity-sidebar" style={{
          width: '260px',
          height: '100%',
          padding: '16px',
          display: 'flex',
          flexDirection: 'column',
          gap: '20px',
          borderRight: '1px solid var(--color-panel-border)',
          background: 'rgba(15, 23, 42, 0.45)',
          backdropFilter: 'blur(12px)',
          overflowY: 'auto',
          animation: 'rgbBorderCycle 8s linear infinite',
          border: '1.5px solid transparent',
          borderRadius: '12px',
          flexShrink: 0
        }}>
          {/* Animated Calendar/Clock */}
          <div style={{ textAlign: 'center', paddingBottom: '12px', borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
            <div style={{ fontSize: '1.6rem', fontWeight: 700, color: 'var(--color-cyan)', fontFamily: 'monospace', textShadow: '0 0 6px var(--color-cyan-glow)' }}>
              {new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
            </div>
            <div style={{ fontSize: '0.7rem', color: 'var(--color-text-secondary)', textTransform: 'uppercase', letterSpacing: '0.08em', marginTop: '4px' }}>
              {new Date().toLocaleDateString([], { weekday: 'long', month: 'short', day: 'numeric' })}
            </div>
            {/* Uptime Timer */}
            <div style={{ fontSize: '0.62rem', color: 'var(--color-success)', marginTop: '8px', fontFamily: 'monospace' }}>
              UPTIME: {Math.floor(uptime / 3600)}h {Math.floor((uptime % 3600) / 60)}m {uptime % 60}s
            </div>
          </div>

          {/* Tech News Headlines */}
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--color-text-primary)', textTransform: 'uppercase', letterSpacing: '0.05em', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span>Tech Headlines</span>
              <RefreshCw size={10} style={{ cursor: 'pointer', opacity: 0.6 }} onClick={() => sendCommand("get news")} />
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', maxHeight: '320px', overflowY: 'auto' }}>
              {newsList.map((item, idx) => (
                <a key={idx} href={item.url} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'none', display: 'flex', flexDirection: 'column', gap: '2px', padding: '6px 8px', background: 'rgba(0,0,0,0.15)', borderRadius: '6px', borderLeft: '2px solid var(--color-cyan)', transition: 'background 0.2s' }}>
                  <span style={{ fontSize: '0.68rem', color: 'var(--color-text-primary)', fontWeight: 500, lineHeight: '1.3' }}>{item.title}</span>
                  <span style={{ fontSize: '0.55rem', color: 'var(--color-text-secondary)' }}>HackerNews</span>
                </a>
              ))}
            </div>
          </div>
        </div>

        {/* Main Floating Dashboard HUD Window */}
        <div className="dashboard-panel">
          
          {/* Header */}
          <div className="dashboard-header">
            
            {/* Search voice prompt input */}
            <div className="search-bar-container">
              <Search size={14} style={{ color: 'var(--color-text-secondary)' }} />
              <input 
                type="text" 
                className="search-input"
                placeholder="Ask proxy something..."
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSend()}
              />
              <button 
                onClick={toggleVoiceRecording}
                style={{ background: 'none', border: 'none', color: isRecording ? 'var(--color-cyan)' : 'var(--color-text-secondary)', cursor: 'pointer', display: 'flex', alignItems: 'center' }}
                title="Speak to browser microphone"
              >
                {isRecording ? <MicOff size={14} /> : <Mic size={14} />}
              </button>
              {window.speechSynthesis && window.speechSynthesis.speaking && (
                <button 
                  onClick={() => window.speechSynthesis.cancel()}
                  style={{ background: 'none', border: 'none', color: 'var(--color-error)', cursor: 'pointer', display: 'flex', alignItems: 'center', marginLeft: '6px' }}
                  title="Stop assistant speaking"
                >
                  <X size={14} />
                </button>
              )}
            </div>

            {/* Categories tab tags */}
            <div className="header-categories">
              <button className={`category-pill ${activeTab === 'dashboard' ? 'active' : ''}`} onClick={() => setActiveTab('dashboard')}>Proxy Control</button>
              <button className={`category-pill ${activeTab === 'vision' ? 'active' : ''}`} onClick={() => setActiveTab('vision')}>Vision Matrix</button>
              <button className={`category-pill ${activeTab === 'system' ? 'active' : ''}`} onClick={() => setActiveTab('system')}>Health Monitor</button>
              <button className={`category-pill ${activeTab === 'settings' ? 'active' : ''}`} onClick={() => setActiveTab('settings')}>Security Lock</button>
            </div>

            {/* Header Right */}
            <div className="header-right" style={{ position: 'relative' }}>
              <button 
                className={`header-icon-btn ${showLayoutCustomizer ? 'active' : ''}`}
                onClick={() => setShowLayoutCustomizer(!showLayoutCustomizer)}
                title="Customize Layout & Cell Sizes"
                style={{ position: 'relative' }}
              >
                <Settings size={16} />
              </button>

              <button className="header-icon-btn" onClick={() => triggerQuickAction("system status")}>
                <Bell size={16} />
                <span className="header-icon-badge" />
              </button>
              
              <div className="profile-card">
                <div className="profile-avatar">R</div>
                <span className="profile-name">Rohith</span>
              </div>

              {/* User Layout & Cell Size Customizer Modal */}
              {showLayoutCustomizer && (
                <div className="layout-customizer-modal">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid rgba(255,255,255,0.08)', paddingBottom: '8px' }}>
                    <span style={{ fontSize: '0.85rem', fontWeight: 700, color: '#ffffff', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Layout Customizer</span>
                    <button 
                      onClick={() => setShowLayoutCustomizer(false)}
                      style={{ background: 'none', border: 'none', color: 'var(--color-text-secondary)', cursor: 'pointer' }}
                    >
                      <X size={14} />
                    </button>
                  </div>

                  {/* Slider 1: Left Stream Column */}
                  <div className="layout-customizer-row">
                    <div className="layout-customizer-label">
                      <span>Stream Stream Width</span>
                      <span className="layout-customizer-val">{colWidthLeft}px</span>
                    </div>
                    <input 
                      type="range" 
                      min="200" 
                      max="500" 
                      value={colWidthLeft} 
                      onChange={(e) => saveLayoutConfig(parseInt(e.target.value), colWidthRight, visualizerSize, bottomGridHeight)}
                      className="layout-slider"
                    />
                  </div>

                  {/* Slider 2: Animation Core Size */}
                  <div className="layout-customizer-row">
                    <div className="layout-customizer-label">
                      <span>3D Core Animation Size</span>
                      <span className="layout-customizer-val">{visualizerSize}px</span>
                    </div>
                    <input 
                      type="range" 
                      min="220" 
                      max="500" 
                      value={visualizerSize} 
                      onChange={(e) => saveLayoutConfig(colWidthLeft, colWidthRight, parseInt(e.target.value), bottomGridHeight)}
                      className="layout-slider"
                    />
                  </div>

                  {/* Slider 3: Right Sidebar Width */}
                  <div className="layout-customizer-row">
                    <div className="layout-customizer-label">
                      <span>Market Watch Width</span>
                      <span className="layout-customizer-val">{colWidthRight}px</span>
                    </div>
                    <input 
                      type="range" 
                      min="160" 
                      max="450" 
                      value={colWidthRight} 
                      onChange={(e) => saveLayoutConfig(colWidthLeft, parseInt(e.target.value), visualizerSize, bottomGridHeight)}
                      className="layout-slider"
                    />
                  </div>

                  {/* Slider 4: Bottom Cards Height */}
                  <div className="layout-customizer-row">
                    <div className="layout-customizer-label">
                      <span>Bottom Widgets Height</span>
                      <span className="layout-customizer-val">{bottomGridHeight}px</span>
                    </div>
                    <input 
                      type="range" 
                      min="100" 
                      max="240" 
                      value={bottomGridHeight} 
                      onChange={(e) => saveLayoutConfig(colWidthLeft, colWidthRight, visualizerSize, parseInt(e.target.value))}
                      className="layout-slider"
                    />
                  </div>

                  {/* Presets */}
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', marginTop: '4px' }}>
                    <span style={{ fontSize: '0.68rem', color: 'var(--color-text-secondary)', textTransform: 'uppercase', fontWeight: 600 }}>Quick Presets</span>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '6px' }}>
                      <button 
                        className="hero-btn hero-btn-secondary" 
                        style={{ padding: '4px 6px', fontSize: '0.65rem' }}
                        onClick={() => saveLayoutConfig(280, 220, 340, 140)}
                      >
                        Default Balanced
                      </button>
                      <button 
                        className="hero-btn" 
                        style={{ padding: '4px 6px', fontSize: '0.65rem' }}
                        onClick={() => saveLayoutConfig(220, 180, 440, 140)}
                      >
                        Large Hologram
                      </button>
                      <button 
                        className="hero-btn hero-btn-secondary" 
                        style={{ padding: '4px 6px', fontSize: '0.65rem' }}
                        onClick={() => saveLayoutConfig(400, 200, 300, 140)}
                      >
                        Wide Stream
                      </button>
                      <button 
                        className="hero-btn hero-btn-secondary" 
                        style={{ padding: '4px 6px', fontSize: '0.65rem' }}
                        onClick={() => saveLayoutConfig(360, 300, 480, 180)}
                      >
                        Full Cinema Max
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>

          </div>

          {/* Grid Layout Body */}
          <div 
            className={`dashboard-body ${activeTab === 'dashboard' ? 'dashboard-layout-scifi' : ''}`}
            style={activeTab === 'dashboard' ? {
              display: 'grid',
              gridTemplateColumns: `${colWidthLeft}px 1.4fr ${colWidthRight}px`,
              gap: '16px',
              flex: 1,
              overflow: 'hidden',
              transition: 'grid-template-columns 0.3s ease'
            } : {}}
          >
            
            {/* Column 1: TRANSCRIPTION STREAM (All conversations between us) */}
            <div className="body-sidebar">
              <div className="sub-panel" style={{ flex: 1, overflow: 'hidden', position: 'relative' }}>
                <div className="hud-corner-decor hud-decor-tl" />
                <div className="hud-corner-decor hud-decor-tr" />
                <div className="hud-corner-decor hud-decor-bl" />
                <div className="hud-corner-decor hud-decor-br" />
                
                <div className="sub-panel-title">
                  <span>Transcription Stream</span>
                  <MessageSquare size={12} style={{ color: 'var(--color-cyan)' }} />
                </div>
                
                <div className="transcription-stream">
                  {history.length === 0 ? (
                    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', opacity: 0.5, gap: '8px' }}>
                      <Activity size={24} className="pulse-dot" style={{ color: 'var(--color-text-secondary)' }} />
                      <p style={{ fontSize: '0.72rem', color: 'var(--color-text-secondary)', textAlign: 'center' }}>
                        Standby. Speak to initiate transcription.
                      </p>
                    </div>
                  ) : (
                    history.map((h, idx) => {
                      // Determine if this is the most recent completed response in history to run the typewriter effect
                      const isLatestResponse = history.findIndex(item => item.response) === idx;
                      
                      return (
                        <React.Fragment key={h.id}>
                          {/* User Speech Bubble */}
                          <div className="transcript-message user">
                            <div className="transcript-label">
                              <span>{h.intent === 'voice_capture' ? 'Voice Captured' : 'User Speech'}</span>
                              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                <span className="transcript-time">{h.timestamp}</span>
                                <button 
                                  onClick={() => cancelTranscriptCommand(h.id)}
                                  title="Cancel & delete command"
                                  style={{ background: 'none', border: 'none', color: 'rgba(239, 68, 68, 0.7)', cursor: 'pointer', padding: '1px 3px', borderRadius: '4px', display: 'flex', alignItems: 'center' }}
                                >
                                  <Trash2 size={11} />
                                </button>
                              </div>
                            </div>
                            <div className="transcript-text">"{h.command}"</div>
                          </div>
                          
                          {/* Agent response bubble (Streaming or Completed) */}
                          {h.response ? (
                            <div className="transcript-message agent">
                              <div className="transcript-label">
                                <span>Proxy Response</span>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                  <span className="transcript-time">{h.timestamp}</span>
                                  <button 
                                    onClick={() => cancelTranscriptCommand(h.id)}
                                    title="Cancel & delete command"
                                    style={{ background: 'none', border: 'none', color: 'rgba(239, 68, 68, 0.7)', cursor: 'pointer', padding: '1px 3px', borderRadius: '4px', display: 'flex', alignItems: 'center' }}
                                  >
                                    <Trash2 size={11} />
                                  </button>
                                </div>
                              </div>
                              <div className="transcript-text">
                                {isLatestResponse ? (
                                  <Typewriter 
                                    text={h.response} 
                                    speed={80} 
                                    onComplete={() => setIsAgentTyping(false)} 
                                  />
                                ) : (
                                  h.response
                                )}
                              </div>
                            </div>
                          ) : (
                            idx === 0 && streamingResponse && (
                              <div className="transcript-message agent streaming">
                                <div className="transcript-label">
                                  <span className="pulse-dot" style={{ color: 'var(--color-cyan)' }}>Proxy Response (Streaming)</span>
                                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                    <span className="transcript-time">{h.timestamp}</span>
                                    <button 
                                      onClick={() => cancelTranscriptCommand(h.id)}
                                      title="Cancel streaming command"
                                      style={{ background: 'none', border: 'none', color: 'rgba(239, 68, 68, 0.7)', cursor: 'pointer', padding: '1px 3px', borderRadius: '4px', display: 'flex', alignItems: 'center' }}
                                    >
                                      <Trash2 size={11} />
                                    </button>
                                  </div>
                                </div>
                                <div className="transcript-text" style={{ color: 'var(--color-cyan)' }}>
                                  {streamingResponse}
                                </div>
                              </div>
                            )
                          )}
                        </React.Fragment>
                      );
                    })
                  )}
                  
                  {/* Interim Live Transcript bubble */}
                  {liveTranscript && (
                    <div className="transcript-message user" style={{ opacity: isPartialSpeech ? 0.6 : 0.9, borderStyle: isPartialSpeech ? 'dashed' : 'solid' }}>
                      <div className="transcript-label">
                        <span className="pulse-dot">{isPartialSpeech ? 'Hearing...' : 'Voice Captured (Corrected)'}</span>
                      </div>
                      <div className="transcript-text" style={{ fontStyle: 'italic', color: isPartialSpeech ? '#cbd5e1' : '#ffffff' }}>
                        "{liveTranscript}"
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Column 2: Main center panel */}
            <div className="body-main">
              
              {activeTab === 'dashboard' ? (
                /* Sci-Fi Central Circular HUD visualizer */
                <div className="sub-panel" style={{ flex: 1, padding: '16px', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', overflow: 'hidden', position: 'relative' }}>
                  <div className="hud-grid-overlay" />
                  <div className="hud-corner-decor hud-decor-tl" />
                  <div className="hud-corner-decor hud-decor-tr" />
                  <div className="hud-corner-decor hud-decor-bl" />
                  <div className="hud-corner-decor hud-decor-br" />
                  
                  <div className="hud-radar-container">
                    
                    {/* Futuristic Concentric Circular HUD rings */}
                    <div style={{ width: `${visualizerSize}px`, height: `${visualizerSize}px`, position: 'relative', display: 'flex', alignItems: 'center', justifyContent: 'center', transition: 'width 0.3s ease, height 0.3s ease' }}>
                      <svg className="hud-svg" viewBox="-12 -12 224 224" width="100%" height="100%" style={{ overflow: 'visible' }}>
                        <defs>
                          <filter id="hud-glow" x="-20%" y="-20%" width="140%" height="140%">
                            <feGaussianBlur stdDeviation="3" result="blur" />
                            <feMerge>
                              <feMergeNode in="blur" />
                              <feMergeNode in="SourceGraphic" />
                            </feMerge>
                          </filter>
                        </defs>
                        
                        {/* Static outer boundary */}
                        <circle cx="100" cy="100" r="95" fill="none" stroke="rgba(56, 189, 248, 0.08)" strokeWidth="1" />
                        
                        {/* Expanding concentric voice wave ripples */}
                        {(isRecording || activeVisualizer) && (
                          <>
                            <circle cx="100" cy="100" className="hud-ripple" fill="none" stroke={rippleColor} strokeWidth="1.5" style={{ transition: 'stroke 0.4s ease' }} />
                            <circle cx="100" cy="100" className="hud-ripple-2" fill="none" stroke={rippleColor} strokeWidth="1.5" style={{ transition: 'stroke 0.4s ease' }} />
                          </>
                        )}
                        
                        {/* Dashed spinning ring 1 (outer) */}
                        <circle 
                          className="hud-spin-clockwise" 
                          cx="100" 
                          cy="100" 
                          r="90" 
                          fill="none" 
                          stroke={activeVisualizer ? "#a855f7" : "var(--color-cyan)"} 
                          strokeWidth="2" 
                          strokeDasharray="45 15 15 15" 
                          style={{ transition: 'stroke 0.4s ease' }}
                          filter="url(#hud-glow)" 
                        />
                        
                        {/* Spinning Ring 2 (middle) */}
                        <circle 
                          className="hud-spin-counter" 
                          cx="100" 
                          cy="100" 
                          r="78" 
                          fill="none" 
                          stroke={activeVisualizer ? "#8b5cf6" : "#2563eb"} 
                          strokeWidth="1.5" 
                          strokeDasharray="8 8 30 8" 
                          style={{ transition: 'stroke 0.4s ease' }}
                        />
                        
                        {/* Ring 3 (Radar tick marks, slow spin) */}
                        <circle 
                          className="hud-spin-slow" 
                          cx="100" 
                          cy="100" 
                          r="68" 
                          fill="none" 
                          stroke="rgba(255,255,255,0.08)" 
                          strokeWidth="3" 
                          strokeDasharray="2 12" 
                        />
                        
                        {/* Central glowing core pulse */}
                        <circle 
                          className={`hud-core-pulse ${activeVisualizer ? 'talking' : ''}`}
                          cx="100" 
                          cy="100" 
                          r="45" 
                          fill="rgba(15, 23, 42, 0.9)" 
                          stroke={activeVisualizer ? "#a855f7" : "var(--color-cyan)"} 
                          strokeWidth="2.5" 
                          style={{ transition: 'stroke 0.4s ease' }}
                          filter="url(#hud-glow)" 
                        />

                        {/* Three layered modulated oscilloscope wave lines inside core */}
                        <path d={wavePath1} fill="none" stroke={activeVisualizer ? "#c084fc" : "#38bdf8"} strokeWidth="2" opacity="0.9" style={{ transition: 'stroke 0.4s ease' }} filter="url(#hud-glow)" />
                        <path d={wavePath2} fill="none" stroke={activeVisualizer ? "#a855f7" : "#0284c7"} strokeWidth="1" opacity="0.6" style={{ transition: 'stroke 0.4s ease' }} />
                        <path d={wavePath3} fill="none" stroke={activeVisualizer ? "#d8b4fe" : "#a5f3fc"} strokeWidth="1" opacity="0.45" style={{ transition: 'stroke 0.4s ease' }} />
                      </svg>
                    </div>
                    
                    {/* HUD Status Text Indicators */}
                    <div className="hud-radar-status">
                      <div className="hud-radar-status-title">System Status</div>
                      <div 
                        className="hud-radar-status-val" 
                        style={{ color: activeVisualizer ? '#a855f7' : isRecording ? '#10b981' : 'var(--color-cyan)', textShadow: activeVisualizer ? '0 0 10px rgba(168, 85, 247, 0.5)' : 'none' }}
                      >
                        {isRecording ? 'LISTENING...' : activeVisualizer ? 'PROCESSING...' : 'STANDBY ACTIVE'}
                      </div>
                    </div>

                  </div>

                  {/* Feature Control Tray / Audio trigger actions */}
                  <div style={{ display: 'flex', gap: '10px', justifyContent: 'center', alignItems: 'center', flexWrap: 'wrap', marginTop: '14px', zIndex: 10, width: '100%' }}>
                    <button 
                      className="hero-btn" 
                      onClick={toggleVoiceRecording} 
                      style={{ 
                        background: isRecording ? 'rgba(239, 68, 68, 0.25)' : 'rgba(56, 189, 248, 0.12)', 
                        color: isRecording ? '#ef4444' : 'var(--color-cyan)',
                        borderColor: isRecording ? 'rgba(239, 68, 68, 0.5)' : 'rgba(56, 189, 248, 0.3)'
                      }}
                    >
                      {isRecording ? <MicOff size={14} /> : <Mic size={14} />} 
                      {isRecording ? 'Mute Mic' : 'Stream Mic Input'}
                    </button>
                    <button className="hero-btn hero-btn-secondary" onClick={() => triggerQuickAction("system status")}>
                      <RefreshCw size={14} /> Diagnostic Scan
                    </button>
                  </div>

                </div>
              ) : (
                /* Tab content loaders */
                <>
                  {activeTab === 'music' && (
                    <div className="sub-panel" style={{ flex: 1, padding: '12px 16px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
                      <div className="sub-panel-title" style={{ fontSize: '1.0rem', marginBottom: '8px' }}>Spotify Media Dashboard</div>
                      <div style={{ display: 'flex', gap: '16px', alignItems: 'center', flex: 1 }}>
                        <div className="music-album-art" style={{ width: '90px', height: '90px', borderRadius: '12px' }}>
                          {nowPlaying ? (
                            <img src={nowPlaying.albumArt} alt="album" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                          ) : (
                            <Play size={24} style={{ color: '#ffffff' }} />
                          )}
                        </div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', flex: 1 }}>
                          <h2 style={{ fontSize: '1.1rem', color: '#ffffff', margin: 0 }}>{nowPlaying ? nowPlaying.song : 'Not Playing'}</h2>
                          <p style={{ fontSize: '0.8rem', color: 'var(--color-text-secondary)', margin: 0 }}>{nowPlaying ? nowPlaying.artist : 'Select music to play'}</p>
                          
                          <div className="music-controls" style={{ gap: '10px', marginTop: '6px' }}>
                            <button className="hero-btn" style={{ padding: '4px 10px', fontSize: '0.7rem' }} onClick={() => sendCommand("play music")}>Play Music</button>
                            <button className="hero-btn hero-btn-secondary" style={{ padding: '4px 10px', fontSize: '0.7rem' }} onClick={() => sendCommand("pause music")}>Pause</button>
                            <button className="hero-btn hero-btn-secondary" style={{ padding: '4px 10px', fontSize: '0.7rem' }} onClick={() => sendCommand("skip music")}>Skip</button>
                          </div>
                        </div>
                      </div>
                      <div className="sub-panel" style={{ background: 'rgba(0,0,0,0.1)', padding: '10px 12px' }}>
                        <div className="sub-panel-title" style={{ fontSize: '0.75rem', marginBottom: '6px' }}>Quick Playlists</div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px' }}>
                          <div className="quick-action-row" style={{ padding: '6px 10px', fontSize: '0.68rem' }} onClick={() => triggerQuickAction("play chill beats")}>Chill Beats</div>
                          <div className="quick-action-row" style={{ padding: '6px 10px', fontSize: '0.68rem' }} onClick={() => triggerQuickAction("play coding music")}>Focus Coding</div>
                        </div>
                      </div>
                    </div>
                  )}

                  {activeTab === 'alarms' && (
                    <div className="sub-panel" style={{ flex: 1, padding: '20px', display: 'flex', flexDirection: 'column', gap: '20px' }}>
                      <div className="sub-panel-title" style={{ fontSize: '1.1rem' }}>Alarms & Reminders Manager</div>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', flex: 1 }}>
                        <div className="sub-panel" style={{ background: 'rgba(0,0,0,0.1)' }}>
                          <div className="sub-panel-title">Set New Timer</div>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                            <div className="quick-action-row" onClick={() => triggerQuickAction("set alarm for 1 minute")}>1 Minute Timer</div>
                            <div className="quick-action-row" onClick={() => triggerQuickAction("set alarm for 5 minutes")}>5 Minute Timer</div>
                            <div className="quick-action-row" onClick={() => triggerQuickAction("set alarm for 10 minutes")}>10 Minute Timer</div>
                            <div className="quick-action-row" onClick={() => triggerQuickAction("set reminder to drink water in 15 minutes")}>Water Drink Reminder</div>
                          </div>
                        </div>
                        <div className="sub-panel" style={{ background: 'rgba(0,0,0,0.1)' }}>
                          <div className="sub-panel-title">Active Timers</div>
                          <div className="alarm-list">
                            {activeAlarms.length === 0 ? (
                              <p style={{ fontSize: '0.78rem', color: 'var(--color-text-secondary)', textAlign: 'center', marginTop: '40px' }}>
                                No active timers running.
                              </p>
                            ) : (
                              activeAlarms.map((item) => (
                                <div key={item.id} className="alarm-card" style={{ padding: '10px 14px', marginBottom: '8px' }}>
                                  <div className="alarm-info">
                                    <span className="alarm-time" style={{ fontSize: '0.9rem' }}>{item.trigger_time}</span>
                                    <span className="alarm-label">{item.type === 'alarm' ? item.label : item.message}</span>
                                  </div>
                                  <button className="alarm-delete-btn" onClick={() => deleteTimer(item.id)}>
                                    <Trash2 size={12} />
                                  </button>
                                </div>
                              ))
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {activeTab === 'amazon' && (
                    <div className="sub-panel" style={{ flex: 1, padding: '20px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
                      <div className="sub-panel-title" style={{ fontSize: '1.1rem' }}>Amazon Shopping Automation</div>
                      <p style={{ fontSize: '0.75rem', color: 'var(--color-text-secondary)' }}>Clicking these cards will automatically launch a browser on the PC and add the item directly into your cart.</p>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '12px', flex: 1 }}>
                        <div className="sub-panel" style={{ justifyContent: 'space-between', cursor: 'pointer', background: 'rgba(0,0,0,0.1)' }} onClick={() => triggerQuickAction("add a gaming keyboard to cart on amazon")}>
                          <div style={{ fontWeight: 600, color: '#ffffff', fontSize: '0.85rem' }}>Mechanical Gaming Keyboard</div>
                          <div style={{ fontSize: '0.7rem', color: 'var(--color-cyan)', marginTop: '10px' }}>Click to Automate &rarr;</div>
                        </div>
                        <div className="sub-panel" style={{ justifyContent: 'space-between', cursor: 'pointer', background: 'rgba(0,0,0,0.1)' }} onClick={() => triggerQuickAction("add a gaming mouse to cart on amazon")}>
                          <div style={{ fontWeight: 600, color: '#ffffff', fontSize: '0.85rem' }}>Wireless Gaming Mouse</div>
                          <div style={{ fontSize: '0.7rem', color: 'var(--color-cyan)', marginTop: '10px' }}>Click to Automate &rarr;</div>
                        </div>
                        <div className="sub-panel" style={{ justifyContent: 'space-between', cursor: 'pointer', background: 'rgba(0,0,0,0.1)' }} onClick={() => triggerQuickAction("add an led monitor to cart on amazon")}>
                          <div style={{ fontWeight: 600, color: '#ffffff', fontSize: '0.85rem' }}>4K Curved LED Monitor</div>
                          <div style={{ fontSize: '0.7rem', color: 'var(--color-cyan)', marginTop: '10px' }}>Click to Automate &rarr;</div>
                        </div>
                      </div>
                    </div>
                  )}

                  {activeTab === 'system' && (
                    <div className="sub-panel" style={{ flex: 1, padding: '12px 16px', display: 'flex', flexDirection: 'column', gap: '12px', overflowY: 'auto' }}>
                      <div className="sub-panel-title" style={{ fontSize: '1.0rem', marginBottom: '4px' }}>System Diagnostics Panel</div>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', flex: 1 }}>
                        <div className="sub-panel" style={{ background: 'rgba(0,0,0,0.1)' }}>
                          <div className="sub-panel-title">Diagnostics Tools</div>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                            <div className="quick-action-row" onClick={() => triggerQuickAction("system status")}>Get CPU / Battery Metrics</div>
                            <div className="quick-action-row" onClick={() => triggerQuickAction("take a screenshot")}>Capture Desktop Screen</div>
                            <div className="quick-action-row" onClick={() => triggerQuickAction("run system diagnostic")}>Run Terminal Query</div>
                          </div>
                        </div>
                        <div className="sub-panel" style={{ background: 'rgba(0,0,0,0.1)' }}>
                          <div className="sub-panel-title">Diagnostic Logs</div>
                          <div style={{ fontSize: '0.72rem', color: 'var(--color-text-secondary)', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                            <div>[Core] SQLite database: CONNECTED (0ms latency)</div>
                            <div>[Mic] sounddevice SAPI audio stream: ONLINE</div>
                            <div>[TTS] SAPI5 COM engine status: BYPASSED (Browser Fallback)</div>
                            <div>[WebSocket] client_type=ui: CONNECTED to Port 8000</div>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {activeTab === 'settings' && (
                    <div className="sub-panel" style={{ flex: 1, padding: '20px', display: 'flex', flexDirection: 'column', gap: '20px', overflowY: 'auto' }}>
                      <div className="sub-panel-title" style={{ fontSize: '1.1rem' }}>Assistant Settings</div>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', flex: 1 }}>
                        <div className="sub-panel" style={{ background: 'rgba(0,0,0,0.1)' }}>
                          <div className="sub-panel-title">Voice Biometrics Lock</div>
                          <p style={{ fontSize: '0.72rem', color: 'var(--color-text-secondary)', marginBottom: '12px' }}>Speaker verification checks voice profiles to prevent unauthorized control.</p>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                            <div className="quick-action-row" style={{ borderColor: 'var(--color-success)' }} onClick={() => triggerQuickAction("enable security lock")}>
                              <span>Enable Speaker Biometrics</span>
                              <span style={{ fontSize: '0.62rem', color: 'var(--color-success)' }}>Active</span>
                            </div>
                            <div className="quick-action-row" style={{ borderColor: '#ef4444' }} onClick={() => triggerQuickAction("disable security lock")}>
                              <span>Disable Speaker Biometrics</span>
                              <span style={{ fontSize: '0.62rem', color: '#ef4444' }}>Off</span>
                            </div>
                          </div>
                        </div>
                        <div className="sub-panel" style={{ background: 'rgba(0,0,0,0.1)' }}>
                          <div className="sub-panel-title">Proxy Theme & Language Settings</div>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                            <div>
                              <div style={{ fontSize: '0.7rem', color: 'var(--color-text-secondary)', marginBottom: '6px' }}>Select Active Theme Preset</div>
                              <select 
                                value={activeTheme} 
                                onChange={(e) => setActiveTheme(e.target.value as any)}
                                style={{ width: '100%', background: 'rgba(0,0,0,0.3)', border: '1px solid var(--color-panel-border)', borderRadius: '6px', padding: '6px 10px', color: '#ffffff', fontSize: '0.75rem', outline: 'none' }}
                              >
                                <option value="steel" style={{ background: '#0b0e13' }}>Steel Blue (Classic)</option>
                                <option value="matrix" style={{ background: '#040b04' }}>Matrix Green (Terminal)</option>
                                <option value="cyber" style={{ background: '#0f0514' }}>Cyberpunk Neon (Vibrant)</option>
                                <option value="nebula" style={{ background: '#090514' }}>Nebula Violet (Mystic)</option>
                              </select>
                            </div>
                            <div>
                              <div style={{ fontSize: '0.7rem', color: 'var(--color-text-secondary)', marginBottom: '6px' }}>Language Response Mode</div>
                              <div style={{ display: 'flex', gap: '10px' }}>
                                <button 
                                  className={`hero-btn ${language === 'en' ? '' : 'hero-btn-secondary'}`} 
                                  style={{ flex: 1, padding: '4px 10px', fontSize: '0.7rem' }}
                                  onClick={() => { setLanguage('en'); saveSetting('language', 'en'); }}
                                >
                                  English
                                </button>
                                <button 
                                  className={`hero-btn ${language === 'hi' ? '' : 'hero-btn-secondary'}`} 
                                  style={{ flex: 1, padding: '4px 10px', fontSize: '0.7rem' }}
                                  onClick={() => { setLanguage('hi'); saveSetting('language', 'hi'); }}
                                >
                                  Hindi (हिन्दी)
                                </button>
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {activeTab === 'vision' && (
                    <div className="sub-panel" style={{ flex: 1, padding: '12px 16px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
                      <div className="sub-panel-title" style={{ fontSize: '1.0rem', marginBottom: '4px' }}>Vision Matrix & Motion Tracker</div>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.2fr', gap: '12px', flex: 1 }}>
                        
                        {/* Left Card: Webcam Gesture Control */}
                        <div className="sub-panel" style={{ background: 'rgba(0,0,0,0.15)', padding: '10px 12px', display: 'flex', flexDirection: 'column', position: 'relative', overflow: 'hidden' }}>
                          <div className="sub-panel-title" style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.78rem', marginBottom: '6px' }}>
                            <Video size={12} style={{ color: 'var(--color-cyan)' }} />
                            <span>Hologram Gesture Tracking</span>
                          </div>
                          <p style={{ fontSize: '0.68rem', color: 'var(--color-text-secondary)', marginBottom: '8px' }}>
                            Steer the 3D hologram core using your webcam motion.
                          </p>
                          
                          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px', flex: 1, justifyContent: 'center' }}>
                            {isWebcamActive ? (
                              <div style={{ position: 'relative', width: '130px', height: '98px', borderRadius: '8px', overflow: 'hidden', border: '1px solid rgba(56, 189, 248, 0.3)', boxShadow: '0 0 10px rgba(56, 189, 248, 0.15)' }}>
                                <video 
                                  ref={videoRef} 
                                  width="130" 
                                  height="98" 
                                  style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', objectFit: 'cover', transform: 'scaleX(-1)' }} 
                                  muted 
                                  playsInline 
                                />
                                <canvas 
                                  ref={canvasRef} 
                                  width="130" 
                                  height="98" 
                                  style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', transform: 'scaleX(-1)', opacity: 0.8 }} 
                                />
                                <div style={{ position: 'absolute', top: '50%', left: '50%', transform: 'translate(-50%, -50%)', width: '20px', height: '20px', border: '0.5px dashed var(--color-cyan)', borderRadius: '50%', pointerEvents: 'none' }} />
                                <div style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '1px', background: 'rgba(56, 189, 248, 0.4)', boxShadow: '0 0 4px var(--color-cyan)', animation: 'laserScan 3s linear infinite', pointerEvents: 'none' }} />
                              </div>
                            ) : (
                              <div style={{ width: '130px', height: '98px', borderRadius: '8px', background: 'rgba(0,0,0,0.3)', border: '1px dashed rgba(255,255,255,0.08)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '6px' }}>
                                <Video size={18} style={{ opacity: 0.3 }} />
                                <span style={{ fontSize: '0.62rem', opacity: 0.4 }}>Sensors Offline</span>
                              </div>
                            )}

                            <button 
                              className={`hero-btn ${isWebcamActive ? 'hero-btn-danger' : ''}`} 
                              onClick={() => setIsWebcamActive(!isWebcamActive)}
                              style={{ width: '100%', padding: '6px 10px', fontSize: '0.7rem' }}
                            >
                              {isWebcamActive ? "Disable Sensors" : "Enable Tracking"}
                            </button>

                            <div style={{ display: 'flex', gap: '10px', fontSize: '0.58rem', fontFamily: 'monospace', color: 'var(--color-text-secondary)', background: 'rgba(0,0,0,0.2)', padding: '2px 8px', borderRadius: '4px' }}>
                              <span>X: <span style={{ color: motionCoords.x !== 0 ? 'var(--color-cyan)' : 'inherit' }}>{motionCoords.x.toFixed(2)}</span></span>
                              <span>Y: <span style={{ color: motionCoords.y !== 0 ? 'var(--color-cyan)' : 'inherit' }}>{motionCoords.y.toFixed(2)}</span></span>
                            </div>
                          </div>
                        </div>

                        {/* Right Card: Screen Scanner */}
                        <div className="sub-panel" style={{ background: 'rgba(0,0,0,0.15)', padding: '10px 12px', display: 'flex', flexDirection: 'column', position: 'relative', overflow: 'hidden' }}>
                          <div className="sub-panel-title" style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.78rem', marginBottom: '6px' }}>
                            <Camera size={12} style={{ color: '#10b981' }} />
                            <span>Proxy Screen Vision</span>
                          </div>
                          
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', flex: 1, height: '100%' }}>
                            <div style={{ position: 'relative', height: '110px', background: 'rgba(0,0,0,0.4)', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.04)', display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>
                              {scannedImage ? (
                                <>
                                  <img 
                                    src={scannedImage} 
                                    alt="Workspace Screenshot" 
                                    style={{ width: '100%', height: '100%', objectFit: 'contain' }} 
                                  />
                                  {isScanning && <div className="laser-bar" />}
                                </>
                              ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '6px', opacity: 0.5 }}>
                                  <Camera size={24} style={{ color: 'var(--color-text-secondary)' }} />
                                  <span style={{ fontSize: '0.65rem', color: 'var(--color-text-secondary)' }}>No scan captured</span>
                                </div>
                              )}
                              {isScanning && (
                                <div style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', background: 'rgba(16, 185, 129, 0.1)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 5 }}>
                                  <span style={{ position: 'absolute', fontSize: '0.68rem', fontWeight: 600, color: '#10b981', letterSpacing: '0.1em', textTransform: 'uppercase', textShadow: '0 0 8px #10b981' }}>Scanning...</span>
                                </div>
                              )}
                            </div>

                            <button 
                              className="hero-btn" 
                              onClick={scanScreen}
                              disabled={isProcessing}
                              style={{ width: '100%', background: '#10b981', border: 'none', color: '#ffffff', cursor: 'pointer', fontSize: '0.7rem', padding: '5px 10px' }}
                            >
                              {isScanning ? "Scanning..." : "Scan Screen"}
                            </button>

                            {scanResult && (
                              <div style={{ padding: '6px 10px', background: 'rgba(0,0,0,0.2)', border: '1px solid rgba(16, 185, 129, 0.15)', borderRadius: '6px', maxHeight: '70px', overflowY: 'auto' }}>
                                <div style={{ fontSize: '0.52rem', textTransform: 'uppercase', color: '#10b981', fontWeight: 700, letterSpacing: '0.05em', marginBottom: '2px' }}>Description</div>
                                <div style={{ fontSize: '0.68rem', color: '#a7f3d0', fontFamily: 'monospace', lineHeight: '1.3' }}>
                                  <Typewriter text={scanResult} speed={30} />
                                </div>
                              </div>
                            )}
                          </div>
                        </div>

                      </div>
                      
                      {/* Laser Bar CSS style block */}
                      <style dangerouslySetInnerHTML={{__html: `
                        .laser-bar {
                          position: absolute;
                          top: 0;
                          left: 0;
                          width: 100%;
                          height: 2px;
                          background: #10b981;
                          box-shadow: 0 0 8px #10b981, 0 0 15px #10b981;
                          animation: laserScan 2.5s linear infinite;
                          z-index: 10;
                        }
                        @keyframes laserScan {
                          0% { top: 0%; }
                          50% { top: 100%; }
                          100% { top: 0%; }
                        }
                      `}} />
                    </div>
                  )}
                </>
              )}

              {/* Bottom Grid Actions & Widgets (only visible inside main dashboard Tab) */}
              {activeTab === 'dashboard' && (
                <div className="bottom-grid" style={{ height: `${bottomGridHeight}px`, flex: 'none', transition: 'height 0.3s ease' }}>
                  
                  {/* Card 1: Music Playback */}
                  <div className="sub-panel" style={{ padding: '10px 14px' }}>
                    <div className="sub-panel-title" style={{ marginBottom: '6px' }}>Music Player</div>
                    <div className="music-player-panel">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px', width: '100%' }}>
                        <div className="music-album-art" style={{ margin: 0, width: '40px', height: '40px' }}>
                          {nowPlaying ? (
                            <img src={nowPlaying.albumArt} alt="album" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                          ) : (
                            <Play size={16} style={{ color: '#ffffff' }} />
                          )}
                        </div>
                        <div style={{ textAlign: 'left', overflow: 'hidden', flex: 1 }}>
                          <div className="music-title" style={{ fontSize: '0.75rem', width: '100%' }}>{nowPlaying ? nowPlaying.song : 'Not Playing'}</div>
                          <div className="music-artist" style={{ fontSize: '0.6rem', margin: 0 }}>{nowPlaying ? nowPlaying.artist : 'Spotify Player'}</div>
                        </div>
                      </div>
                      
                      <div className="music-controls" style={{ marginTop: '8px', gap: '10px' }}>
                        <button className="music-ctrl-btn" onClick={() => sendCommand("play music")} title="Play">
                          <Play size={12} />
                        </button>
                        <button className="music-ctrl-btn music-play-btn" style={{ width: '22px', height: '22px' }} onClick={() => sendCommand("pause music")} title="Pause">
                          <Pause size={12} />
                        </button>
                        <button className="music-ctrl-btn" onClick={() => sendCommand("skip music")} title="Skip">
                          <SkipForward size={12} />
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Card 2: Active Timers & Alarms */}
                  <div className="sub-panel" style={{ padding: '10px 14px' }}>
                    <div className="sub-panel-title" style={{ marginBottom: '6px' }}>Alarms & Alerts</div>
                    <div className="alarm-list">
                      {activeAlarms.length === 0 ? (
                        <p style={{ fontSize: '0.65rem', color: 'var(--color-text-secondary)', textAlign: 'center', marginTop: '12px' }}>
                          No active timers.
                        </p>
                      ) : (
                        activeAlarms.map((item) => (
                          <div key={item.id} className="alarm-card" style={{ padding: '6px 10px' }}>
                            <div className="alarm-info">
                              <span className="alarm-time" style={{ fontSize: '0.75rem' }}>{item.trigger_time}</span>
                              <span className="alarm-label" style={{ fontSize: '0.58rem' }}>{item.type === 'alarm' ? item.label : item.message}</span>
                            </div>
                            <button className="alarm-delete-btn" onClick={() => deleteTimer(item.id)}>
                              <Trash2 size={10} />
                            </button>
                          </div>
                        ))
                      )}
                    </div>
                  </div>

                  {/* Card 3: Quick Commands Panel */}
                  <div className="sub-panel" style={{ padding: '10px 14px' }}>
                    <div className="sub-panel-title" style={{ marginBottom: '6px' }}>Quick Actions</div>
                    <div className="quick-actions-list">
                      <div className="quick-action-row" style={{ padding: '6px 10px', fontSize: '0.68rem' }} onClick={() => triggerQuickAction("open notepad")}>
                        <span>Open Notepad</span>
                        <ChevronRight size={8} />
                      </div>
                      <div className="quick-action-row" style={{ padding: '6px 10px', fontSize: '0.68rem' }} onClick={() => triggerQuickAction("open calculator")}>
                        <span>Open Calculator</span>
                        <ChevronRight size={8} />
                      </div>
                    </div>
                  </div>

                </div>
              )}

            </div>

            {/* Column 3: SCIFI RESOURCE TELEMETRY (CPU, Graphs, Analytics, Dials & Gauges) */}
            <div className="body-sidebar">
              
              {/* Telemetry Line Graph */}
              <div className="sub-panel" style={{ position: 'relative' }}>
                <div className="hud-corner-decor hud-decor-tl" />
                <div className="hud-corner-decor hud-decor-tr" />
                <div className="hud-corner-decor hud-decor-bl" />
                <div className="hud-corner-decor hud-decor-br" />
                
                <div className="sub-panel-title">
                  <span>Core Diagnostics</span>
                  <Cpu size={12} style={{ color: 'var(--color-cyan)' }} filter="drop-shadow(0 0 4px var(--color-cyan))" />
                </div>
                
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  
                  {/* Real-time Live SVG shifting graph */}
                  <div style={{ width: '100%', height: '80px', background: 'rgba(0,0,0,0.15)', borderRadius: '10px', overflow: 'hidden', border: '1px solid rgba(255,255,255,0.03)', position: 'relative' }}>
                    <div className="hud-grid-overlay" />
                    <svg width="100%" height="100%">
                      <defs>
                        <linearGradient id="chart-grad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="var(--color-cyan)" stopOpacity="0.4" />
                          <stop offset="100%" stopColor="var(--color-cyan)" stopOpacity="0" />
                        </linearGradient>
                      </defs>
                      {/* Area under the line */}
                      <path d={renderCpuAreaPath()} fill="url(#chart-grad)" />
                      {/* Live plot line */}
                      <polyline points={renderCpuSvgPath()} fill="none" stroke="var(--color-cyan)" strokeWidth="2" style={{ transition: 'all 0.5s ease' }} />
                    </svg>
                  </div>
                  
                  <div className="telemetry-row">
                    <span className="telemetry-label"><Activity size={10} /> CPU Load</span>
                    <span className="telemetry-value" style={{ color: cpuLoad > 75 ? '#ef4444' : 'var(--color-cyan)' }}>{cpuLoad}%</span>
                  </div>
                  <div className="telemetry-row">
                    <span className="telemetry-label"><Layers size={10} /> RAM Usage</span>
                    <span className="telemetry-value">{ramLoad}%</span>
                  </div>
                  <div className="telemetry-row">
                    <span className="telemetry-label"><RefreshCw size={10} /> Network Rate</span>
                    <span className="telemetry-value">{netLoad} KB/s</span>
                  </div>
                </div>
              </div>

              {/* Holographic GPS / Target Scanning Map */}
              <div className="sub-panel" style={{ flex: 1, position: 'relative', overflow: 'hidden' }}>
                <div className="hud-grid-overlay" />
                <div className="hud-corner-decor hud-decor-tl" />
                <div className="hud-corner-decor hud-decor-tr" />
                <div className="hud-corner-decor hud-decor-bl" />
                <div className="hud-corner-decor hud-decor-br" />
                
                <div className="sub-panel-title">
                  <span>Tactical Matrix</span>
                  <MapPin size={12} style={{ color: 'var(--color-cyan)' }} />
                </div>
                
                <div style={{ flex: 1, width: '100%', position: 'relative', background: 'rgba(0,0,0,0.1)', borderRadius: '10px', border: '1px solid rgba(255,255,255,0.03)', overflow: 'hidden' }}>
                  <svg width="100%" height="100%" viewBox="0 0 100 100" style={{ overflow: 'visible' }}>
                    {/* Grid line axes */}
                    <line x1="50" y1="0" x2="50" y2="100" stroke="rgba(56,189,248,0.15)" strokeWidth="0.5" />
                    <line x1="0" y1="50" x2="100" y2="50" stroke="rgba(56,189,248,0.15)" strokeWidth="0.5" />
                    {/* Concentric radar sweeps */}
                    <circle cx="50" cy="50" r="20" fill="none" stroke="rgba(56,189,248,0.1)" strokeWidth="0.5" />
                    <circle cx="50" cy="50" r="35" fill="none" stroke="rgba(56,189,248,0.08)" strokeWidth="0.5" strokeDasharray="2 4" />
                    <circle cx="50" cy="50" r="45" fill="none" stroke="rgba(56,189,248,0.05)" strokeWidth="0.5" />
                    
                    {/* Scanning radar line sweep */}
                    <line x1="50" y1="50" x2="90" y2="10" stroke="var(--color-cyan)" strokeWidth="1" opacity="0.35" />
                    
                    {/* Glowing coordinates target node */}
                    <g transform="translate(68, 32)">
                      <circle cx="0" cy="0" r="2" fill="#ef4444" className="pulse-dot" />
                      <circle cx="0" cy="0" r="5" fill="none" stroke="#ef4444" strokeWidth="0.5" opacity="0.6" />
                    </g>
                    <g transform="translate(25, 62)">
                      <circle cx="0" cy="0" r="1.5" fill="var(--color-success)" className="pulse-dot" />
                    </g>
                  </svg>
                  
                  {/* Digital HUD text info overlay */}
                  <div style={{ position: 'absolute', bottom: '8px', left: '8px', fontFamily: 'monospace', fontSize: '0.58rem', color: 'rgba(255,255,255,0.4)', display: 'flex', flexDirection: 'column', gap: '2px' }}>
                    <span>LAT: 23.0225° N</span>
                    <span>LON: 72.5714° E</span>
                    <span style={{ color: 'var(--color-cyan)' }}>SECURE WAKE: ACTIVE</span>
                  </div>
                </div>
              </div>

            </div>

          </div>

        </div>

        {/* Right Stocks Watchlist Sidebar */}
        <div className="sub-panel right-stocks-sidebar" style={{
          width: '180px',
          height: '100%',
          padding: '12px',
          display: 'flex',
          flexDirection: 'column',
          gap: '14px',
          borderLeft: '1px solid var(--color-panel-border)',
          background: 'rgba(15, 23, 42, 0.45)',
          backdropFilter: 'blur(12px)',
          overflowY: 'auto',
          borderRadius: '12px',
          flexShrink: 0
        }}>
          <div style={{ fontSize: '0.7rem', fontWeight: 700, color: 'var(--color-text-primary)', textTransform: 'uppercase', letterSpacing: '0.05em', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span>Market Watch (₹ INR)</span>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <button 
                onClick={() => setShowAddStock(!showAddStock)} 
                style={{ background: 'rgba(56, 189, 248, 0.15)', border: '1px solid rgba(56, 189, 248, 0.3)', color: 'var(--color-cyan)', cursor: 'pointer', borderRadius: '50%', width: '18px', height: '18px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}
                title="Add or Modify Stock"
              >
                <Plus size={10} />
              </button>
              <Activity size={12} style={{ color: 'var(--color-cyan)' }} />
            </div>
          </div>

          {/* Live Indian Stock Search & Autocomplete Bar */}
          <div style={{ position: 'relative', width: '100%' }}>
            <div style={{ display: 'flex', alignItems: 'center', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: '14px', padding: '4px 8px' }}>
              <Search size={10} style={{ color: 'var(--color-text-secondary)', marginRight: '4px' }} />
              <input 
                type="text"
                placeholder="Search (e.g. waar)..."
                value={stockSearchQuery}
                onChange={(e) => handleStockSearch(e.target.value)}
                style={{ background: 'none', border: 'none', color: '#ffffff', fontSize: '0.65rem', outline: 'none', width: '100%' }}
              />
              {stockSearchQuery && (
                <X size={10} style={{ cursor: 'pointer', opacity: 0.6 }} onClick={() => { setStockSearchQuery(''); setStockSearchResults([]); }} />
              )}
            </div>

            {/* Instant Autocomplete Results Dropdown */}
            {stockSearchQuery && (
              <div style={{ position: 'absolute', top: '100%', left: 0, right: 0, marginTop: '4px', background: 'rgba(15, 23, 42, 0.95)', backdropFilter: 'blur(12px)', border: '1px solid var(--color-cyan)', borderRadius: '8px', padding: '6px', zIndex: 100, boxShadow: '0 8px 24px rgba(0,0,0,0.6)', maxHeight: '180px', overflowY: 'auto' }}>
                {isSearchingStocks ? (
                  <div style={{ fontSize: '0.62rem', color: 'var(--color-text-secondary)', padding: '6px', textAlign: 'center' }}>Searching NSE...</div>
                ) : stockSearchResults.length === 0 ? (
                  <div style={{ fontSize: '0.62rem', color: 'var(--color-text-secondary)', padding: '6px', textAlign: 'center' }}>No stock found</div>
                ) : (
                  stockSearchResults.map((resItem, idx) => (
                    <div 
                      key={idx} 
                      onClick={() => {
                        saveStocks([...stocksList.filter(s => s.symbol !== resItem.symbol), resItem]);
                        setStockSearchQuery('');
                        setStockSearchResults([]);
                      }}
                      style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '6px 8px', borderRadius: '6px', cursor: 'pointer', transition: 'background 0.2s', borderBottom: '1px solid rgba(255,255,255,0.03)' }}
                      onMouseEnter={(e) => e.currentTarget.style.background = 'rgba(56, 189, 248, 0.15)'}
                      onMouseLeave={(e) => e.currentTarget.style.background = 'transparent'}
                    >
                      <div style={{ display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
                        <span style={{ fontSize: '0.7rem', fontWeight: 700, color: 'var(--color-cyan)' }}>{resItem.symbol}</span>
                        <span style={{ fontSize: '0.55rem', color: '#cbd5e1', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: '90px' }}>{resItem.name}</span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <span style={{ fontSize: '0.65rem', fontFamily: 'monospace', color: '#ffffff' }}>₹{resItem.price.toFixed(2)}</span>
                        <span style={{ fontSize: '0.6rem', color: 'var(--color-success)', fontWeight: 700 }}>+ Add</span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>

          {/* Add / Modify Stock Form Modal */}
          {showAddStock && (
            <div style={{ background: 'rgba(0,0,0,0.3)', padding: '8px', borderRadius: '8px', border: '1px solid var(--color-panel-border)', display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <input 
                type="text" 
                placeholder="Symbol (e.g. WAAREEENER)" 
                value={newStockSymbol} 
                onChange={(e) => setNewStockSymbol(e.target.value)}
                style={{ width: '100%', background: 'rgba(0,0,0,0.4)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '4px', padding: '4px 6px', color: '#ffffff', fontSize: '0.68rem', outline: 'none' }}
              />
              <input 
                type="number" 
                placeholder="Price (₹)" 
                value={newStockPrice} 
                onChange={(e) => setNewStockPrice(e.target.value)}
                style={{ width: '100%', background: 'rgba(0,0,0,0.4)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '4px', padding: '4px 6px', color: '#ffffff', fontSize: '0.68rem', outline: 'none' }}
              />
              <div style={{ display: 'flex', gap: '6px', marginTop: '2px' }}>
                <button 
                  onClick={handleAddStock}
                  style={{ flex: 1, background: 'var(--color-cyan)', color: '#0b0e13', border: 'none', borderRadius: '4px', padding: '4px', fontSize: '0.65rem', fontWeight: 700, cursor: 'pointer' }}
                >
                  Save Ticker
                </button>
                <button 
                  onClick={() => setShowAddStock(false)}
                  style={{ background: 'rgba(255,255,255,0.1)', color: '#ffffff', border: 'none', borderRadius: '4px', padding: '4px 8px', fontSize: '0.65rem', cursor: 'pointer' }}
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
          
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {stocksList.map((stock, idx) => (
              <div key={idx} className="stock-card-row" style={{ position: 'relative', display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '6px 8px', background: 'rgba(0,0,0,0.15)', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.02)' }}>
                <div style={{ display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
                  <span style={{ fontSize: '0.72rem', fontWeight: 700, color: '#ffffff' }}>{stock.symbol}</span>
                  <span style={{ fontSize: '0.55rem', color: 'var(--color-text-secondary)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: '75px' }}>{stock.name}</span>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <span style={{ fontSize: '0.68rem', fontWeight: 600, color: '#ffffff', fontFamily: 'monospace' }}>₹{stock.price.toFixed(2)}</span>
                    <button 
                      onClick={() => handleDeleteStock(stock.symbol)}
                      style={{ background: 'none', border: 'none', color: 'rgba(239,68,68,0.6)', cursor: 'pointer', padding: '2px', display: 'flex', alignItems: 'center' }}
                      title={`Remove ${stock.symbol}`}
                    >
                      <Trash2 size={9} />
                    </button>
                  </div>
                  <span style={{ fontSize: '0.58rem', fontWeight: 600, color: stock.change >= 0 ? 'var(--color-success)' : 'var(--color-error)', fontFamily: 'monospace' }}>
                    {stock.change >= 0 ? '+' : ''}{stock.change.toFixed(2)}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

      </div>

      {/* Floating HUD Popup Modal Overlay */}
      {activePopup && (
        <div style={{
          position: 'fixed',
          top: '50%',
          left: '50%',
          transform: 'translate(-50%, -50%)',
          width: '90%',
          maxWidth: '500px',
          background: 'rgba(15, 23, 42, 0.88)',
          backdropFilter: 'blur(20px)',
          WebkitBackdropFilter: 'blur(20px)',
          border: activePopup.status === 'processing' ? '1px solid rgba(56, 189, 248, 0.3)' : activePopup.status === 'error' ? '1px solid rgba(239, 68, 68, 0.3)' : '1px solid rgba(16, 185, 129, 0.3)',
          borderRadius: '16px',
          padding: '24px',
          boxShadow: activePopup.status === 'processing' 
            ? '0 25px 50px -12px rgba(0, 0, 0, 0.6), 0 0 30px rgba(56, 189, 248, 0.25)' 
            : activePopup.status === 'error' 
              ? '0 25px 50px -12px rgba(0, 0, 0, 0.6), 0 0 30px rgba(239, 68, 68, 0.25)' 
              : '0 25px 50px -12px rgba(0, 0, 0, 0.6), 0 0 30px rgba(16, 185, 129, 0.25)',
          zIndex: 9999,
          animation: 'fadeIn 0.25s cubic-bezier(0.16, 1, 0.3, 1) forwards',
          pointerEvents: 'auto'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
            <span style={{ 
              fontSize: '0.75rem', 
              textTransform: 'uppercase', 
              letterSpacing: '0.1em',
              fontWeight: 700,
              color: activePopup.status === 'processing' ? '#38bdf8' : activePopup.status === 'error' ? '#ef4444' : '#10b981',
              display: 'flex',
              alignItems: 'center',
              gap: '8px'
            }}>
              <span className={activePopup.status === 'processing' ? 'pulse-dot' : ''} style={{
                width: '8px',
                height: '8px',
                borderRadius: '50%',
                background: activePopup.status === 'processing' ? '#38bdf8' : activePopup.status === 'error' ? '#ef4444' : '#10b981',
                boxShadow: activePopup.status === 'processing' ? '0 0 8px #38bdf8' : 'none'
              }} />
              {activePopup.status === 'processing' ? 'Proxy Processing...' : activePopup.status === 'error' ? 'Execution Error' : 'Proxy Responded'}
            </span>
            <button 
              onClick={() => setActivePopup(null)}
              style={{
                background: 'none',
                border: 'none',
                color: 'rgba(255, 255, 255, 0.4)',
                cursor: 'pointer',
                fontSize: '1.25rem',
                padding: '0 4px',
                lineHeight: 1
              }}
              title="Close HUD panel"
            >
              &times;
            </button>
          </div>

          <div style={{ marginBottom: activePopup.response ? '16px' : '0' }}>
            <div style={{ fontSize: '0.75rem', color: 'var(--color-text-secondary)', marginBottom: '4px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Prompt</div>
            <div style={{ fontSize: '1.1rem', fontWeight: 500, color: '#ffffff', lineHeight: '1.4' }}>
              "{activePopup.command}"
            </div>
          </div>

          {activePopup.response ? (
            <div style={{ 
              borderTop: '1px solid rgba(255, 255, 255, 0.08)', 
              paddingTop: '16px',
              animation: 'slideUp 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards'
            }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--color-text-secondary)', marginBottom: '4px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Answer</div>
              <div style={{ fontSize: '1.05rem', color: '#a5f3fc', lineHeight: '1.5', fontWeight: 500 }}>
                {activePopup.response}
              </div>
            </div>
          ) : (
            activePopup.status === 'processing' && streamingResponse && (
              <div style={{ 
                borderTop: '1px solid rgba(255, 255, 255, 0.08)', 
                paddingTop: '16px',
              }}>
                <div style={{ fontSize: '0.75rem', color: 'var(--color-text-secondary)', marginBottom: '4px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Answer (Streaming)</div>
                <div style={{ fontSize: '1.05rem', color: 'var(--color-cyan)', lineHeight: '1.5', fontWeight: 500 }}>
                  {streamingResponse}
                </div>
              </div>
            )
          )}
        </div>
      )}

      {/* Real-time Subtitles / Live Transcript Popup */}
      {liveTranscript && (
        <div style={{
          position: 'fixed',
          bottom: '100px',
          left: '50%',
          transform: 'translateX(-50%)',
          background: 'rgba(15, 23, 42, 0.82)',
          backdropFilter: 'blur(16px)',
          WebkitBackdropFilter: 'blur(16px)',
          border: '1px solid rgba(255, 255, 255, 0.1)',
          borderRadius: '24px',
          padding: '10px 22px',
          boxShadow: '0 10px 30px -5px rgba(0, 0, 0, 0.5), 0 0 20px rgba(56, 189, 248, 0.15)',
          zIndex: 9998,
          pointerEvents: 'none',
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          animation: 'slideUp 0.25s cubic-bezier(0.16, 1, 0.3, 1) forwards'
        }}>
          <span className="pulse-dot" style={{
            width: '6px',
            height: '6px',
            borderRadius: '50%',
            background: isPartialSpeech ? '#94a3b8' : '#38bdf8',
            boxShadow: isPartialSpeech ? 'none' : '0 0 8px #38bdf8'
          }} />
          <span style={{ fontSize: '0.75rem', textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--color-text-secondary)', fontWeight: 700 }}>
            {isPartialSpeech ? 'Hearing:' : 'Corrected:'}
          </span>
          <span style={{ fontSize: '0.9rem', color: isPartialSpeech ? '#cbd5e1' : '#ffffff', fontWeight: 500 }}>
            "{liveTranscript}"
          </span>
        </div>
      )}

      {/* Background 3D Canvas rendering the Glass panel (kept for full functional support) */}
      <div className="webxr-canvas">
        <Canvas camera={{ position: [0, 0, 3], fov: 45 }}>
          <Suspense fallback={null}>
            <Panel 
              activeSkill={activeSkill} 
              statusEvent={statusEvent} 
              isProcessing={isProcessing || isAgentTyping} 
              motion={motionCoords}
            />
          </Suspense>
        </Canvas>
      </div>

      {/* Cinematic startup logo intro */}
      {showIntro && (
        <div style={{
          position: 'absolute',
          top: 0,
          left: 0,
          width: '100vw',
          height: '100vh',
          background: '#04060a',
          zIndex: 99999,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          animation: 'fadeOut 0.8s ease-out 2.8s forwards'
        }}>
          <div style={{ position: 'relative', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '14px' }}>
            <div style={{ width: '80px', height: '80px', border: '3px solid var(--color-cyan)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin 1.2s linear infinite', boxShadow: '0 0 15px var(--color-cyan-glow)' }} />
            <h1 style={{ fontFamily: 'Outfit', color: '#ffffff', fontSize: '2.2rem', fontWeight: 800, letterSpacing: '0.15em', textShadow: '0 0 12px var(--color-cyan-glow)' }}>
              PROXY APEX
            </h1>
            <p style={{ fontFamily: 'monospace', color: 'var(--color-cyan)', fontSize: '0.72rem', letterSpacing: '0.3em', textTransform: 'uppercase' }}>
              Initializing spatial neural link...
            </p>
          </div>
        </div>
      )}

      <style dangerouslySetInnerHTML={{__html: `
        @keyframes rgbBorderCycle {
          0% { border-color: var(--color-cyan); }
          25% { border-color: var(--color-accent-blue); }
          50% { border-color: var(--color-success); }
          75% { border-color: var(--color-warning); }
          100% { border-color: var(--color-cyan); }
        }
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
        @keyframes fadeOut {
          0% { opacity: 1; visibility: visible; }
          100% { opacity: 0; visibility: hidden; pointer-events: none; }
        }
      `}} />
      
    </div>
  );
};

export default App;
