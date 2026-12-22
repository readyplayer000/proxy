import time
import os
from fastapi import APIRouter, Response
from fastapi.responses import FileResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from .websocket import sio
from .models import CommandRequest

router = APIRouter()

# Define some basic Prometheus metrics
REQUEST_COUNT = Counter(
    "api_requests_total", "Total number of HTTP/WebSocket API requests", ["method", "endpoint"]
)
REQUEST_LATENCY = Histogram(
    "api_request_latency_seconds", "Average latency of API requests", ["endpoint"]
)
COMMANDS_PROCESSED = Counter(
    "commands_processed_total", "Total commands routed through assistant", ["status"]
)

@router.get("/health")
async def health():
    REQUEST_COUNT.labels(method="GET", endpoint="/health").inc()
    return {"status": "ok", "timestamp": time.time()}

@router.get("/metrics")
async def metrics():
    # Return Prometheus metrics
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@router.post("/api/command")
async def trigger_command(req: CommandRequest):
    REQUEST_COUNT.labels(method="POST", endpoint="/api/command").inc()
    # Forward the command to the core daemon via socket.io room
    await sio.emit("process_command", {"command": req.command}, room="core_room")
    COMMANDS_PROCESSED.labels(status="received").inc()
    return {"status": "dispatched", "command": req.command}

@router.get("/api/wallpaper")
async def get_wallpaper():
    """
    Retrieves the current Windows desktop wallpaper image path from the registry
    or the TranscodedWallpaper copy, and streams it to the React UI.
    """
    try:
        if os.name == 'nt':
            import winreg
            try:
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop")
                wallpaper_path, _ = winreg.QueryValueEx(key, "Wallpaper")
                winreg.CloseKey(key)
                if wallpaper_path and os.path.exists(wallpaper_path):
                    return FileResponse(wallpaper_path)
            except Exception:
                pass
            
            # Fallback to TranscodedWallpaper file copy
            appdata = os.environ.get("APPDATA")
            if appdata:
                transcoded = os.path.join(appdata, r"Microsoft\Windows\Themes\TranscodedWallpaper")
                if os.path.exists(transcoded):
                    return FileResponse(transcoded, media_type="image/jpeg")

        # Fallback to public folder background.jpg
        default_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ui", "public", "background.jpg"))
        if os.path.exists(default_path):
            return FileResponse(default_path)
    except Exception:
        pass
        
    return Response(status_code=404)

@router.get("/api/screenshot")
async def get_screenshot():
    """
    Serves the latest captured desktop screenshot image from the workspace.
    """
    path1 = "screenshot.png"
    path2 = "../screenshot.png"
    for p in [path1, path2]:
        if os.path.exists(p):
            return FileResponse(p, media_type="image/png")
    return Response(status_code=404)

# --- Indian Stock Market (INR) Endpoints ---
import urllib.request
import json
from typing import Optional

INDIAN_STOCKS_DB = [
    {"symbol": "WAAREEENER", "name": "Waaree Energies Ltd", "price": 2717.00, "change": 2.11},
    {"symbol": "RELIANCE", "name": "Reliance Industries Ltd", "price": 1334.80, "change": 0.45},
    {"symbol": "TCS", "name": "Tata Consultancy Services", "price": 2452.70, "change": -0.65},
    {"symbol": "INFY", "name": "Infosys Ltd", "price": 1175.10, "change": 1.12},
    {"symbol": "TATAMOTORS", "name": "Tata Motors Ltd", "price": 685.40, "change": 1.85},
    {"symbol": "ZOMATO", "name": "Zomato Ltd", "price": 215.30, "change": 3.20},
    {"symbol": "SUZLON", "name": "Suzlon Energy Ltd", "price": 54.20, "change": 4.15},
    {"symbol": "IREDA", "name": "IREDA Ltd", "price": 184.60, "change": -1.10},
    {"symbol": "HDFCBANK", "name": "HDFC Bank Ltd", "price": 1620.50, "change": 0.80},
    {"symbol": "ICICIBANK", "name": "ICICI Bank Ltd", "price": 1210.40, "change": 0.55},
    {"symbol": "SBIN", "name": "State Bank of India", "price": 840.10, "change": -0.30},
    {"symbol": "ADANIENT", "name": "Adani Enterprises Ltd", "price": 2950.00, "change": 2.45},
    {"symbol": "TATASTEEL", "name": "Tata Steel Ltd", "price": 142.30, "change": 0.90},
    {"symbol": "BHARTIARTL", "name": "Bharti Airtel Ltd", "price": 1640.00, "change": 1.05},
    {"symbol": "HAL", "name": "Hindustan Aeronautics Ltd", "price": 4250.00, "change": 3.10},
    {"symbol": "BEL", "name": "Bharat Electronics Ltd", "price": 285.00, "change": 1.50},
    {"symbol": "JIOFIN", "name": "Jio Financial Services", "price": 320.50, "change": 0.75},
    {"symbol": "PAYTM", "name": "One97 Communications", "price": 780.00, "change": -2.10},
    {"symbol": "SWIGGY", "name": "Swiggy Ltd", "price": 465.00, "change": 1.40}
]

def fetch_live_nse_quote(symbol: str):
    clean_sym = symbol.upper().replace(".NS", "").strip()
    base_info = next((s for s in INDIAN_STOCKS_DB if s["symbol"] == clean_sym), None)
    
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{clean_sym}.NS"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            meta = data['chart']['result'][0]['meta']
            price = meta['regularMarketPrice']
            prev_close = meta.get('chartPreviousClose', price)
            change = round(((price - prev_close) / prev_close) * 100, 2) if prev_close else 0.0
            name = meta.get('shortName', base_info['name'] if base_info else f"{clean_sym} Ltd")
            return {
                "symbol": clean_sym,
                "name": name,
                "price": round(float(price), 2),
                "change": change
            }
    except Exception:
        if base_info:
            return base_info
        return {
            "symbol": clean_sym,
            "name": f"{clean_sym} Ltd",
            "price": 500.00,
            "change": 0.00
        }

@router.get("/api/stocks/search")
async def search_stocks(q: Optional[str] = ""):
    REQUEST_COUNT.labels(method="GET", endpoint="/api/stocks/search").inc()
    query = q.lower().strip() if q else ""
    if not query:
        return {"results": INDIAN_STOCKS_DB[:5]}
    
    matched = []
    for s in INDIAN_STOCKS_DB:
        if query in s["symbol"].lower() or query in s["name"].lower() or (query in ["waar", "waa", "waaree"] and "waaree" in s["name"].lower()):
            matched.append(s)
            
    if not matched:
        matched = [{
            "symbol": query.upper(),
            "name": f"{query.upper()} Ltd",
            "price": 1000.00,
            "change": 0.00
        }]
    return {"results": matched[:8]}

@router.get("/api/stocks/quote")
async def get_stock_quote(symbol: str):
    REQUEST_COUNT.labels(method="GET", endpoint="/api/stocks/quote").inc()
    data = fetch_live_nse_quote(symbol)
    return data

