from typing import Any, Dict, Optional
from pydantic import BaseModel

class StatusMessage(BaseModel):
    event: str
    skill: str
    message: str
    data: Optional[Dict[str, Any]] = None

class CommandRequest(BaseModel):
    command: str
