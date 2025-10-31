from pydantic import BaseModel, Field
from typing import Dict, Any
from datetime import datetime

class Event(BaseModel):
    """
    Model Pydantic untuk validasi skema event yang masuk.
    """
    topic: str = Field(..., min_length=1)
    event_id: str = Field(..., min_length=1)
    timestamp: datetime
    source: str = Field(..., min_length=1)
    payload: Dict[str, Any]

class StatsResponse(BaseModel):
    """
    Model Pydantic untuk response endpoint /stats.
    """
    received: int
    unique_processed: int
    duplicate_dropped: int
    topics: list[str]
    uptime_seconds: float
