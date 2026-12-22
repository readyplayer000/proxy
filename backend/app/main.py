import logging
import os
from dotenv import load_dotenv

# Load local environment variables
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import socketio
from .routes import router
from .websocket import sio

# Configure basic logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("antigravity.backend")

fastapi_app = FastAPI(
    title="Proxy Assistant API Backend",
    description="Backend API and WebSocket bridge for the Proxy Assistant Spatial UI",
    version="1.0.0"
)

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register endpoints
fastapi_app.include_router(router)

logger.info("Initializing combined FastAPI and Socket.IO ASGI application")

# Wrap the FastAPI application under the socket.io ASGI wrapper so that it intercepts socket.io requests
app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app)
