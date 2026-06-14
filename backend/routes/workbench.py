"""
Workbench Routes
================
API endpoints for workflow discovery, session management, step execution,
and output generation.
"""

import json
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import FileResponse

from models.workbench import (
    GenerateOutputRequest,
    GenerateOutputResponse,
    OutputFormat,
    SessionStatusResponse,
    StartSessionRequest,
    StartSessionResponse,
    StepExecuteResponse,
    StepInputRequest,
    WorkflowDetailResponse,
    WorkflowListResponse,
)
from services.workbench_service import (
    workbench_service,
    get_download_path,
    cleanup_old_downloads,
)

router = APIRouter(prefix="/workbench", tags=["workbench"])
logger = logging.getLogger(__name__)


async def _resolve_uid(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
) -> str:
    """Resolve user id from Bearer token or X-User-Id. Use guest id if neither provided."""
    if authorization and authorization.startswith("Bearer "):
        try:
            from routes.auth import get_current_user
            return await get_current_user(authorization)
        except Exception as e:
            logger.debug(f"Workbench auth fallback — token invalid: {e}")
    if x_user_id:
        return x_user_id
    return f"guest_{uuid.uuid4().hex[:12]}"


# ── Workflow catalogue ───────────────────────────────────────────────


@router.get("/workflows", response_model=WorkflowListResponse)
async def list_workflows():
    """List all available workflows."""
    workflows = workbench_service.list_workflows()
    return WorkflowListResponse(workflows=workflows, total=len(workflows))


@router.get("/workflows/{workflow_id}", response_model=WorkflowDetailResponse)
async def get_workflow(workflow_id: str):
    """Get full details for a single workflow."""
    workflow = workbench_service.get_workflow(workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail=f"Workflow '{workflow_id}' not found")
    return WorkflowDetailResponse(workflow=workflow)


# ── Session management ───────────────────────────────────────────────


@router.post("/sessions", response_model=StartSessionResponse)
async def start_session(
    request: Request,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """Create a new workflow session."""
    try:
        body_raw = await request.json()
    except Exception as e:
        raise HTTPException(status_code=422, detail="Invalid JSON body")
    if isinstance(body_raw, str):
        try:
            body_raw = json.loads(body_raw)
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=422, detail=f"Body is a string but not valid JSON: {e}")
    try:
        body = StartSessionRequest(**body_raw)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))
    uid = await _resolve_uid(authorization, x_user_id)
    try:
        session = workbench_service.create_session(
            workflow_id=body.workflow_id,
            user_id=uid,
            initial_inputs=body.inputs,
        )
        return StartSessionResponse(session=session, message="Session created.")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/sessions/{session_id}", response_model=SessionStatusResponse)
async def get_session(
    session_id: str,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """Get the current state of a session."""
    uid = await _resolve_uid(authorization, x_user_id)
    session = workbench_service.get_session(session_id, user_id=uid)
    if session is None or session.user_id != uid:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionStatusResponse(session=session)


@router.get("/sessions", response_model=list)
async def list_sessions(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """List all sessions for the authenticated user."""
    uid = await _resolve_uid(authorization, x_user_id)
    sessions = workbench_service.list_sessions(uid)
    return [SessionStatusResponse(session=s) for s in sessions]


# ── Step execution ───────────────────────────────────────────────────


@router.post("/sessions/{session_id}/step", response_model=StepExecuteResponse)
async def execute_step(
    session_id: str,
    request: Request,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """Execute the next step in the session (optionally providing input)."""
    body_raw = None
    try:
        body_raw = await request.json()
    except Exception:
        pass
    if body_raw is not None:
        if isinstance(body_raw, str):
            try:
                body_raw = json.loads(body_raw)
            except json.JSONDecodeError:
                raise HTTPException(status_code=422, detail="Body is a string but not valid JSON")
        try:
            body = StepInputRequest(**body_raw)
            step_input = body.data
        except Exception as e:
            raise HTTPException(status_code=422, detail=str(e))
    else:
        step_input = None

    uid = await _resolve_uid(authorization, x_user_id)
    session = workbench_service.get_session(session_id, user_id=uid)
    if session is None or session.user_id != uid:
        raise HTTPException(
            status_code=404,
            detail="Session not found. It may have expired (e.g. server restarted). Please start the workflow again.",
        )

    try:
        return await workbench_service.execute_step(session_id, step_input)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── Output generation ────────────────────────────────────────────────


@router.post("/sessions/{session_id}/generate", response_model=GenerateOutputResponse)
async def generate_output(
    session_id: str,
    request: Request,
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
):
    """Generate a downloadable file from a completed session."""
    try:
        body_raw = await request.json()
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid JSON body")
    if isinstance(body_raw, str):
        try:
            body_raw = json.loads(body_raw)
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=422, detail=f"Body is a string but not valid JSON: {e}")
    try:
        body = GenerateOutputRequest(**body_raw)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    uid = await _resolve_uid(authorization, x_user_id)
    session = workbench_service.get_session(session_id, user_id=uid)
    if session is None or session.user_id != uid:
        raise HTTPException(status_code=404, detail="Session not found")

    return await workbench_service.generate_output(session_id, body.format)


# ── File download (no auth; token is short-lived secret) ─────────────────────

@router.get("/download/{token}")
async def download_workbench_file(token: str):
    """
    Download a generated workflow file (PDF, etc.) by token.
    Token is returned from POST .../generate and expires after ~10 minutes.
    """
    cleanup_old_downloads()
    entry = get_download_path(token)
    if not entry:
        raise HTTPException(status_code=404, detail="Download not found or expired")
    path, content_type, filename = entry
    import os
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File no longer available")
    return FileResponse(
        path,
        media_type=content_type,
        filename=filename,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
