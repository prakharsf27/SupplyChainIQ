import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ReportType = Literal[
    "executive",
    "delivery_performance",
    "demand_forecasts",
    "seller_performance",
    "inventory_scenarios",
]
ReportFormat = Literal["csv", "pdf"]


class ReportRequest(BaseModel):
    report_type: ReportType
    format: ReportFormat = "csv"
    start_date: date | None = None
    end_date: date | None = None
    category: str | None = None
    limit: int = Field(default=200, ge=1, le=5000)


class ReportHistoryItem(BaseModel):
    id: uuid.UUID
    report_type: str
    format: str
    filename: str
    filters: dict[str, Any] | None
    row_count: int
    created_at: datetime


class PipelineRunItem(BaseModel):
    id: uuid.UUID
    pipeline_name: str
    layer: str
    status: str
    records_processed: int
    records_rejected: int
    quality_summary: dict[str, Any] | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None
    duration_seconds: float | None


class ModelRegistryItem(BaseModel):
    id: uuid.UUID
    model_name: str
    task_type: str
    algorithm: str
    version: str
    is_active: bool
    metadata_json: dict[str, Any] | None
    trained_at: datetime


class ModelMetricItem(BaseModel):
    split_name: str
    metric_name: str
    metric_value: float
    metadata_json: dict[str, Any] | None


class CopilotStatusResponse(BaseModel):
    provider: Literal["gemini", "bedrock", "unavailable", "development"]
    gemini_configured: bool
    bedrock_configured: bool
    model_name: str | None = None
    available_tools: list[str]
    message: str


class CopilotConversationCreateRequest(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=200)


class CopilotConversationRenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class CopilotChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: uuid.UUID | None = None


class CopilotMessageItem(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    tool_sources: dict[str, Any] | None
    provider: str
    model_name: str | None = None
    response_metadata: dict[str, Any] | None = None
    created_at: datetime


class CopilotChatResponse(BaseModel):
    conversation_id: uuid.UUID
    conversation_title: str
    user_message: CopilotMessageItem
    assistant_message: CopilotMessageItem
    provider: str
    model_name: str
    tools_used: list[str]


class CopilotConversationSummary(BaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
