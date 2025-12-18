from pydantic import BaseModel, Field, ConfigDict  # Tambah ConfigDict
from datetime import datetime
from typing import Dict, Any

class Event(BaseModel):
    topic: str
    event_id: str = Field(..., description="ID unik untuk deduplikasi")
    timestamp: datetime
    source: str
    payload: Dict[str, Any]

    # Ganti class Config lama dengan model_config
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "topic": "user-login",
                "event_id": "evt_12345",
                "timestamp": "2023-10-27T10:00:00Z",
                "source": "auth-service",
                "payload": {"user_id": 99, "status": "success"}
            }
        }
    )