# Proxy (Proxy Apex) — Spatial AI Voice & Desktop Assistant

Proxy is a voice-first desktop AI assistant and spatial HUD platform built with **FastAPI**, **Socket.IO**, **Vosk offline speech recognition**, **spectral voice biometrics**, **hybrid ML + LLM NLU** (**NVIDIA NIM** / **Google Gemini 2.5 Flash**), and a **React + Three.js** glassmorphic interface.

---

## Architecture

```mermaid
flowchart LR
    Mic["Microphone (sounddevice + Vosk STT)"] --> Daemon["Core Daemon (core/daemon.py)"]
    UI["Spatial HUD UI (React + Three.js :3000)"] <-->|Socket.IO / REST| API["FastAPI + Socket.IO (:8000)"]
    Daemon <-->|Socket.IO client_type=core| API
    Daemon --> Auth["Speaker Biometrics (core/speaker_auth.py)"]
    Daemon --> NLU["Hybrid NLU (core/nlu.py)"]
    NLU -->|Local Intents| Skills["17 Skill Plugins (skills/skill_*.py)"]
    NLU -->|General / RAG Queries| Agent["Workflow Engine (core/workflow_engine.py)"]
    Agent --> Skills
    Agent --> DB["SQLite (models/antigravity.db)"]
    Skills --> DB
    API --> Prom["Prometheus (:9090)"] --> Graf["Grafana (:3001)"]
```

---

## Key Features

### 1. Always-On Wake Word, Continuous Conversation & Compound Commands
- **Wake-word activation:** Listens offline via `sounddevice` + `Vosk` (`vosk-model-small-en-us-0.15`, auto-downloaded by `core/stt.py` on first non-mock run) using `APEX_WAKE_WORD` (default `proxy`) plus phonetic variants (`hey proxy`, `roxy`, `proxi`, etc.).
- **30-second conversation window:** Saying the wake word opens a 30s continuous follow-up session (`CONVERSATION_TIMEOUT = 30.0`), exited early via `"stop"`, `"exit"`, `"goodbye"`, `"cancel"`, `"stop listening"`, or `"go to sleep"`.
- **Compound multi-tasking:** Splits chained commands on `and` / `then` (e.g., `"open notepad and set volume to 50"`) and executes each step sequentially.
- **Echo suppression & transcript repair:** Locks microphone capture during TTS responses (`acquire_speak_lock`) and repairs homophones/app names via LLM (`correct_sentence` in `core/gemini_client.py`) and phonetic mappings.

### 2. Spectral Voice Biometric Lock
- Captures a rolling 2.5-second audio ring buffer (`16 kHz`) during speech capture.
- Extracts a mean-normalized log-FFT spectral signature (`512`-sample Hann window, `256`-sample hop) and verifies speakers via cosine similarity (`SIMILARITY_THRESHOLD = 0.88`).
- Supports 3-take enrollment (`scripts/enroll_voice.py`) and runtime toggling (`"enable security lock"` / `"disable security lock"`).

### 3. Hybrid NLU & Agentic RAG Workflow Engine
- **Zero-latency local NLU:** Intercepts custom voice macros from SQLite, classifies intents with a trained TF-IDF (`ngram_range=(1, 2)`) + Logistic Regression model (`models/vectorizer.pkl`, `models/clf.pkl`), and falls back to keyword rules when confidence `< 0.5`.
- **Dual LLM backend:** Supports **NVIDIA NIM** (`NVIDIA_API_KEY`, default `meta/llama-3.3-70b-instruct`) and **Google Gemini** (`GEMINI_API_KEY`, `gemini-2.5-flash` with fallback to `gemini-1.5-flash` / `gemini-1.5-pro`), with rolling 20-turn memory and English / Hindi (`hi`) output modes.
- **Agentic tool loop (`WorkflowEngine`):** Runs up to 5 reasoning iterations (`cognitive_core` ↔ `execute_tool`) across `query_project_database` (SQLite `command_history` + local workspace file search), `search_web`, and `system_metrics`, streaming tokens live to the UI over Socket.IO (`speech_chunk`).

### 4. Spatial 3D HUD & Vision Matrix (`ui/`)
- **Three.js 3D Hologram Core (`Panel.tsx`):** Frosted glass `RoundedBox` (`MeshPhysicalMaterial`), morphing `MeshDistortMaterial` core, rotating neon orbit & dual wireframe gyro rings, and 120 neural particles whose color adapts to the active skill.
- **Webcam Gesture Steering (`Vision Matrix`):** Computes frame-to-frame optical motion vectors from the browser webcam (`160x120`) to tilt and shift the 3D hologram in real time.
- **Desktop Screen Vision:** Captures the desktop via `PIL.ImageGrab`, analyzes open windows with Gemini 2.5 Flash vision (`analyze_image`), and renders the screenshot + typewriter summary in the UI.
- **Interactive Dashboard & Widgets:**
  - Concentric SVG oscilloscope waveform HUD + live interim/corrected speech subtitles.
  - Real-time `Transcription Stream` with word-by-word typewriter replies and per-command cancellation.
  - **4 Themes** (`steel`, `matrix`, `cyber`, `nebula`) and a **Layout Customizer** modal (4 column/widget size sliders + 4 quick presets persisted to `localStorage`).
  - **Market Watch (₹ INR):** Watchlist persisted in `localStorage` with live NSE stock search & quotes (`/api/stocks/search`, `/api/stocks/quote`).
  - **Tech Headlines:** Live top stories from Hacker News (`skill_news.py`).
  - **Music Player, Alarms & Reminders Manager, Amazon Quick-Automator, System Diagnostics, and Security Settings.**
  - **Browser Speech fallback:** `SpeechRecognition` mic input and `SpeechSynthesis` TTS (`en-US` and `hi-IN`).

### 5. Observability & Native Desktop Integration
- **Prometheus & Grafana:** Exposes `/metrics` (`api_requests_total`, `api_request_latency_seconds`, `commands_processed_total`) scraped every 15s by Prometheus (`monitoring/prometheus.yml`).
- **Windows Integration:** Native PowerShell tray balloon notifications (`core/toast.py`), Windows wallpaper streaming (`GET /api/wallpaper`), `keybd_event` volume control, `LockWorkStation`, `schtasks` app launching, and CIM CPU/battery telemetry.

---

## Built-in Skills (17 Modules)

All skills live in `skills/skill_<intent>.py` and are dynamically loaded by `skills/__init__.py`.

| Skill Module | Intent | Capabilities |
| :--- | :--- | :--- |
| `skill_windows.py` | `windows` | System volume (`0–100%`), lock workstation, launch desktop apps & Explorer folders (`Downloads`, `Documents`, `Pictures`, `Music`, `Desktop`), open web apps in browser, CPU & battery metrics |
| `skill_system.py` | `system` | Desktop screenshot + Gemini Vision analysis, whitelisted terminal diagnostics, Windows power actions (`shutdown`, `restart`, `sleep`, `hibernate`), toggle voice biometrics lock, Python/OS status |
| `skill_alarm.py` | `alarm` | Relative (`"10 seconds"`, `"5 minutes"`) and absolute (`"08:00"`, `"8:00 pm"`) alarms persisted in SQLite (`alarms`) and polled every 1s |
| `skill_reminder.py` | `reminder` | Relative and absolute reminders persisted in SQLite (`reminders`) with toast + voice alert |
| `skill_notes.py` | `notes` | Add, list, and delete persistent notes in SQLite (`notes`) |
| `skill_learn_command.py` | `learn_command` | Teach custom voice macros (`"when I say <trigger> do <action>"`) stored in SQLite (`custom_commands`) |
| `skill_music.py` | `music` | Matches and plays `.mp3` files from `~/Music`, opens YouTube search playback, skips tracks, or adjusts music volume |
| `skill_ml_query.py` | `ml_query` | Offline TF-IDF + cosine similarity mood/semantic track matcher against built-in track descriptions |
| `skill_weather.py` | `weather` | Auto-detects city via `ipinfo.io` and queries OpenWeatherMap (or mock response when `USE_MOCK_SERVICES=true`) |
| `skill_email.py` | `email` | Sends emails (with optional file attachment) via Gmail SMTP (`smtp.gmail.com:587` + STARTTLS) or mock mode |
| `skill_amazon.py` | `amazon` | Headful Playwright Chromium automation on `amazon.in` to search a product, open the first listing, and click Add to Cart |
| `skill_search.py` | `search` | Fetches topic summaries from the Wikipedia REST API (or mock mode) |
| `skill_calculator.py` | `calculator` | Evaluates spoken arithmetic (`plus`, `minus`, `times`, `divided by`) and percentage increase/decrease queries |
| `skill_news.py` | `news` | Fetches top 5 Hacker News stories via the Firebase API with offline fallback |
| `skill_stocks.py` | `stocks` | Returns Indian stock quotes in ₹ INR (`WAAREEENER`, `RELIANCE`, `TCS`, `INFY`, `TATAMOTORS`, or custom ticker) |
| `skill_mqtt.py` | `mqtt` | Smart-home device control interface (`light`, `fan`, `ac`, `thermostat`, `tv`, `air purifier`, `geyser`, `heater`, `door` — simulated `[MOCK MQTT]` publisher) |
| `skill_gemini_query.py` | `gemini_query` | Handles direct conversational responses and local fallback replies |

---

## Code Snippets

### Dynamic Skill Dispatch (`skills/__init__.py`)
```python
def execute_skill(intent: str, entities: dict, sio_client=None) -> dict:
    module_name = f"skills.skill_{intent}"
    try:
        module = importlib.import_module(module_name)
        if hasattr(module, "handle"):
            return module.handle(entities, sio_client)
        return {
            "status": "error",
            "message": f"Skill module '{intent}' is missing a handle() implementation."
        }
    except ImportError as e:
        ...
```

### Spectral Voice Biometrics (`core/speaker_auth.py`)
```python
SIMILARITY_THRESHOLD = 0.88  # Cosine similarity cutoff for voice verification

def compute_spectral_signature(audio_data: np.ndarray) -> np.ndarray:
    if len(audio_data) < WINDOW_SIZE:
        audio_data = np.pad(audio_data, (0, WINDOW_SIZE - len(audio_data)), 'constant')

    window = np.hanning(WINDOW_SIZE)
    num_frames = (len(audio_data) - WINDOW_SIZE) // HOP_SIZE + 1
    fft_frames = []

    for i in range(num_frames):
        start = i * HOP_SIZE
        frame = audio_data[start:start + WINDOW_SIZE] * window
        fft_mag = np.abs(np.fft.rfft(frame))
        fft_frames.append(np.log10(fft_mag + 1e-5))

    avg_signature = np.mean(fft_frames, axis=0)
    return avg_signature - np.mean(avg_signature)
```

### Hybrid Local-First NLU (`core/nlu.py`)
```python
# Intercept custom commands from SQLite
custom_action = db.get_custom_command(text_clean)
if custom_action:
    text = custom_action

raw_intent = self.classify_intent(text)
mapped_intent = INTENT_MAPPING.get(raw_intent, raw_intent)

# Resolve local device & utility intents immediately offline with 0 latency
if mapped_intent in [
    "windows", "music", "alarm", "reminder", "weather",
    "system", "calculator", "notes", "news", "stocks"
]:
    entities = self.extract_entities(mapped_intent, text)
    entities["raw_command"] = text
    return {"command": text, "intent": mapped_intent, "entities": entities}
```

### Agentic Workflow Engine Loop (`core/workflow_engine.py`)
```python
async def run(self, query: str, sio_client=None) -> str:
    state: AgentState = {
        "messages": [{"role": "user", "content": query}],
        "next_step": "cognitive_core",
        "loop_count": 0,
        "query": query,
        "final_response": ""
    }

    current_node = "cognitive_core"
    while current_node != "end":
        if current_node in self.nodes:
            state = await self.nodes[current_node](state, sio_client)
            current_node = state["next_step"]
        else:
            break

    return await self.generate_final_response_stream(state, sio_client)
```

### Real-Time REST -> Socket.IO Command Bridge (`backend/app/routes.py`)
```python
@router.post("/api/command")
async def trigger_command(req: CommandRequest):
    REQUEST_COUNT.labels(method="POST", endpoint="/api/command").inc()
    await sio.emit("process_command", {"command": req.command}, room="core_room")
    COMMANDS_PROCESSED.labels(status="received").inc()
    return {"status": "dispatched", "command": req.command}
```

### 3D Hologram Gesture Steering (`ui/src/components/Panel.tsx`)
```tsx
useFrame((state) => {
  const elapsed = state.clock.getElapsedTime();
  if (panelRef.current) {
    const motionY = motion ? motion.y * -0.7 : 0;
    const motionX = motion ? motion.x * 0.7 : 0;

    panelRef.current.position.y = Math.sin(elapsed * 1.2) * 0.15 + motionY;
    panelRef.current.position.x = motionX;
    panelRef.current.rotation.x = Math.sin(elapsed * 0.6) * 0.04 + (motion ? motion.y * 0.6 : 0);
    panelRef.current.rotation.y = Math.cos(elapsed * 0.8) * 0.04 + (motion ? motion.x * 0.6 : 0);
  }
});
```

---

## Project Structure

```text
proxy/
├── backend/
│   ├── Dockerfile
│   └── app/
│       ├── main.py              # Combined FastAPI + Socket.IO ASGI entrypoint
│       ├── models.py            # Pydantic schemas (StatusMessage, CommandRequest)
│       ├── routes.py            # REST, Prometheus /metrics, wallpaper, screenshot & NSE stock APIs
│       └── websocket.py         # Socket.IO rooms (core_room / ui_room) & event bridge
├── core/
│   ├── Dockerfile
│   ├── daemon.py                # Wake-word loop, compound splitter, alarm/reminder poller
│   ├── db.py                    # SQLite persistence (alarms, reminders, history, profiles, macros, notes)
│   ├── gemini_client.py         # NVIDIA NIM & Gemini NLU, streaming, transcript correction & vision
│   ├── logger.py                # Structured JSON stdout logger
│   ├── nlu.py                   # TF-IDF + LogisticRegression classifier, rules & entity extraction
│   ├── speaker_auth.py          # Spectral FFT voiceprint verification
│   ├── stt.py                   # Vosk offline STT + sounddevice rolling audio buffer
│   ├── toast.py                 # Native Windows PowerShell tray balloon notifications
│   ├── tts.py                   # Browser SpeechSynthesis TTS bridge
│   └── workflow_engine.py       # Multi-step agent loop & local workspace/SQLite RAG
├── models/
│   ├── clf.pkl                  # Pre-trained LogisticRegression intent classifier
│   └── vectorizer.pkl           # Pre-trained TF-IDF bigram vectorizer
├── monitoring/
│   └── prometheus.yml           # Scrape target for backend:8000
├── scripts/
│   ├── enroll_voice.py          # 3-take microphone voiceprint enrollment script
│   ├── nlu_data.json            # Intent training corpus
│   ├── run_antigravity_background.ps1  # Windows multi-service background launcher
│   └── train_nlu.py             # Train & verify NLU scikit-learn models
├── skills/                      # 17 modular intent plugins (skill_*.py)
├── ui/
│   ├── Dockerfile.ui            # Multi-stage Node 20 -> Nginx build
│   ├── package.json             # React 18, Three.js, R3F, Drei, Socket.IO client, Vite
│   └── src/
│       ├── App.tsx              # Spatial HUD, tabs, telemetry, webcam motion, market watch
│       ├── Theme.tsx            # Base glass material & palette config
│       ├── sockets.ts           # Socket.IO client & browser SpeechSynthesis helpers
│       └── components/
│           ├── Panel.tsx        # Three.js frosted glass panel, morphing orb & gyro rings
│           └── StatusBubble.tsx # Floating status notifications
├── .env.example                 # Environment template
├── docker-compose.yml           # Full 5-service stack (backend, core, ui, prometheus, grafana)
└── requirements.txt             # Python dependencies
```

---

## Configuration (`.env`)

Copy `.env.example` to `.env` and populate the variables you need:

```bash
cp .env.example .env
```

| Variable | Default / Example | Description |
| :--- | :--- | :--- |
| `USE_MOCK_SERVICES` | `true` | When `true`, skips microphone capture and uses simulated weather/email/search responses |
| `BACKEND_URL` | `http://localhost:8000` | URL used by `core/daemon.py` to connect to the FastAPI Socket.IO server (`http://backend:8000` in Docker) |
| `VOSK_MODEL_PATH` | `models/vosk-model-small-en-us-0.15` | Path to Vosk model (auto-downloaded from Alphacephei if absent and `USE_MOCK_SERVICES=false`) |
| `APEX_WAKE_WORD` | `proxy` | Wake-word prefix used by `core/daemon.py` and `scripts/enroll_voice.py` |
| `LOG_LEVEL` | `INFO` | JSON logger verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `GEMINI_API_KEY` | — | Optional Google Gemini API key for LLM NLU, streaming RAG, and desktop screenshot Vision |
| `NVIDIA_API_KEY` | — | Optional NVIDIA NIM API key (takes precedence over Gemini for NLU, transcript repair, and streaming) |
| `NVIDIA_MODEL` | `meta/llama-3.3-70b-instruct` | Model ID for NVIDIA NIM chat completions |
| `OPENWEATHER_API_KEY` | — | OpenWeatherMap API key (falls back to mock weather if `mock` or `USE_MOCK_SERVICES=true`) |
| `APEX_SMTP_USER` | — | Gmail address for `skill_email.py` |
| `APEX_SMTP_PASS` | — | Gmail App Password for `skill_email.py` |
| `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` | — | Reserved Spotify credentials in `.env.example` |
| `VITE_BACKEND_URL` | `http://<host>:8000` | Optional build/runtime override for the React UI backend connection |

---

## Setup & Running Locally

### Option 1: Local Python + React Dev Servers (Windows Recommended for Mic & Desktop Control)

1. **Create a Python virtual environment and install dependencies:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   # Optional: required for Gemini LLM/Vision and desktop screenshot capture
   pip install google-generativeai pillow
   ```

2. **Install UI dependencies:**
   ```powershell
   cd ui
   npm install
   cd ..
   ```

3. **Start all services in 3 terminals (or use the Windows background launcher):**
   ```powershell
   # Terminal 1: FastAPI + Socket.IO backend
   cd backend
   uvicorn app.main:app --host 127.0.0.1 --port 8000

   # Terminal 2: Core daemon (run from repo root)
   python -m core.daemon

   # Terminal 3: React + Three.js Spatial UI
   cd ui
   npm run dev
   ```
   Or run the background launcher script on Windows:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/run_antigravity_background.ps1
   ```
   Open **http://localhost:3000** for the Spatial UI and **http://127.0.0.1:8000/docs** for the FastAPI Swagger UI.

### Option 2: Docker Compose Stack

```bash
docker compose up --build
```

| Service | Port | Purpose |
| :--- | :--- | :--- |
| `ui` | `3000` | Nginx-served Spatial UI (`http://localhost:3000`) |
| `backend` | `8000` | FastAPI + Socket.IO + `/metrics` (`http://localhost:8000`) |
| `prometheus` | `9090` | Metrics dashboard (`http://localhost:9090`) |
| `grafana` | `3001` | Visualization dashboards (`http://localhost:3001`) |
| `core` | — | Core daemon connected to `backend` |

> **Note:** Desktop-only features (`sounddevice` microphone capture, Windows `LockWorkStation`, volume keys, `schtasks` app launch) require running `core.daemon` directly on the host rather than inside the Linux container.

---

## Voice Enrollment & NLU Training

- **Enroll your voiceprint (3 takes of `"Hey Proxy"`):**
  ```bash
  python scripts/enroll_voice.py
  ```
- **Retrain or verify the local NLU classifier (`scripts/nlu_data.json`):**
  ```bash
  python scripts/train_nlu.py          # Train and verify models/vectorizer.pkl & models/clf.pkl
  python scripts/train_nlu.py --verify # Run verification queries against saved models
  ```

---

## REST & Socket.IO API

### REST Endpoints (`backend/app/routes.py`)
| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check returning `{ "status": "ok", "timestamp": ... }` |
| `GET` | `/metrics` | Prometheus metrics (`api_requests_total`, `api_request_latency_seconds`, `commands_processed_total`) |
| `POST` | `/api/command` | Dispatches `{"command": "..."}` to `core_room` via Socket.IO |
| `GET` | `/api/wallpaper` | Streams the active Windows desktop wallpaper (falls back to `ui/public/background.jpg`) |
| `GET` | `/api/screenshot` | Serves the latest captured `screenshot.png` |
| `GET` | `/api/stocks/search?q=waar` | Searches the NSE Indian stock list (returns up to 8 matches) |
| `GET` | `/api/stocks/quote?symbol=RELIANCE` | Fetches live `.NS` price from Yahoo Finance with local fallback |

**Trigger a command via `curl`:**
```bash
curl -X POST http://localhost:8000/api/command \
  -H "Content-Type: application/json" \
  -d '{"command": "set volume to 40 and open notepad"}'
```

### Socket.IO Events (`backend/app/websocket.py`)
- **UI → Backend → Core (`core_room`):** `ui_command` (`process_command`), `save_setting`, `set_mic_muted`, `cancel_command`
- **Core → Backend → UI (`ui_room`):** `core_status` (`status_update`), `speech_response` (`play_speech`), `raw_speech_captured`, `raw_speech_partial`, `speech_chunk`, `open_web_url`

---

## Example Commands

- **System & Apps:** `"open notepad"`, `"open youtube in edge"`, `"open downloads folder"`, `"set volume to 50"`, `"lock screen"`, `"take a screenshot"`, `"system status"`
- **Productivity:** `"set alarm for 5 minutes"`, `"remind me to drink water in 15 minutes"`, `"add a note to review PR 42"`, `"list notes"`, `"delete note 1"`
- **Custom Macros:** `"when I say coding mode do open vscode and play coding music"`
- **Media & Web:** `"play Midnight Rain on youtube"`, `"find me a song that feels like walking in rain"`, `"search wikipedia for quantum computing"`, `"get news"`
- **Utilities & Shopping:** `"increase 100 by 15%"`, `"weather in Mumbai"`, `"stock price of reliance"`, `"add a gaming keyboard to cart on amazon"`
- **Biometrics & Agentic Q&A:** `"enable security lock"`, `"disable security lock"`, `"what did I run earlier in my workspace?"`
