"""
Workbench Models
================
Pydantic schemas for workflows, sessions, and execution state.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class WorkflowStatus(str, Enum):
    AVAILABLE = "available"
    COMING_SOON = "coming_soon"
    BETA = "beta"


class OutputFormat(str, Enum):
    EXCEL = "excel"
    POWERPOINT = "powerpoint"
    WORD = "word"
    PDF = "pdf"
    MARKDOWN = "markdown"


class SessionStatus(str, Enum):
    CREATED = "created"
    RUNNING = "running"
    AWAITING_INPUT = "awaiting_input"
    COMPLETED = "completed"
    FAILED = "failed"


class WorkflowStep(BaseModel):
    id: str
    title: str
    description: str
    requires_input: bool = False
    input_schema: Optional[Dict[str, Any]] = None


class WorkflowDefinition(BaseModel):
    id: str
    title: str
    short_description: str
    long_description: str
    icon: str
    color: str
    status: WorkflowStatus
    output_formats: List[OutputFormat]
    steps: List[WorkflowStep]
    tags: List[str] = []
    estimated_duration: str = ""
    data_sources: List[str] = []


class WorkflowListResponse(BaseModel):
    workflows: List[WorkflowDefinition]
    total: int


class WorkflowDetailResponse(BaseModel):
    workflow: WorkflowDefinition


# --- Session models ---

class SessionStepState(BaseModel):
    step_id: str
    status: str = "pending"  # pending | running | completed | failed
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class WorkflowSession(BaseModel):
    id: str
    workflow_id: str
    user_id: str
    status: SessionStatus = SessionStatus.CREATED
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    current_step_index: int = 0
    step_states: List[SessionStepState] = []
    inputs: Dict[str, Any] = {}
    outputs: Dict[str, Any] = {}
    ai_context: Dict[str, Any] = {}


class StartSessionRequest(BaseModel):
    workflow_id: str
    inputs: Dict[str, Any] = {}


class StartSessionResponse(BaseModel):
    session: WorkflowSession
    message: str


class SessionStatusResponse(BaseModel):
    session: WorkflowSession


class StepInputRequest(BaseModel):
    step_id: str
    data: Dict[str, Any]


class StepExecuteResponse(BaseModel):
    session: WorkflowSession
    step_output: Optional[Dict[str, Any]] = None
    message: str


class GenerateOutputRequest(BaseModel):
    session_id: str
    format: OutputFormat


class GenerateOutputResponse(BaseModel):
    status: str
    download_url: Optional[str] = None
    message: str
