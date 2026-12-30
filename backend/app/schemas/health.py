from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    status: Literal["connected", "disconnected"]
    latency_ms: float | None = Field(default=None, description="Round-trip SELECT 1 latency in ms")
    error: str | None = Field(default=None, description="Safe error summary if disconnected")


class ServiceStatus(BaseModel):
    bedrock_configured: bool
    gemini_configured: bool = False
    ai_provider: Literal["gemini", "bedrock", "unavailable"] = "unavailable"
    ai_model: str | None = None
    phase: str = "Phase 8 — Production"


class HealthResponse(BaseModel):
    status: Literal["healthy", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    uptime_seconds: float
    database: DatabaseHealth
    capabilities: ServiceStatus


class LivenessResponse(BaseModel):
    status: Literal["alive"]
    timestamp: datetime


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    database: DatabaseHealth
    timestamp: datetime
