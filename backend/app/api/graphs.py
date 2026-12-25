"""Graphs API router for workflow management."""
from typing import Any, Optional
import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import ModelBase
from app.core.database import get_session
from app.models.model import DiffusionModel


router = APIRouter(prefix="/api/v1/graphs", tags=["graphs"])


def _extract_model_ids(workflow: dict) -> list[str]:
    """Extract model UUIDs from workflow node model_id fields."""
    ids: list[str] = []
    nodes = workflow.get("nodes", [])
    for node in nodes:
        model_id = node.get("model_id")
        if model_id is not None and str(model_id).strip():
            mid = str(model_id)
            ids.append(mid)
    return ids


async def _validate_model_ids_exist(
    model_ids: list[str], session: AsyncSession
) -> list[str]:
    """Validate that model UUIDs exist in the database. Returns existing ID strings."""
    if not model_ids:
        return []

    existing: list[str] = []
    for mid in model_ids:
        # Validate UUID format; invalid UUIDs are treated as missing models
        try:
            uuid_uuid = uuid.UUID(mid)
        except ValueError:
            continue
        result = await session.get(DiffusionModel, uuid_uuid)
        if result is not None:
            existing.append(mid)
    return existing


@router.post("", response_model=dict, status_code=201)
async def create_workflow(
    workflow: dict = Body(
        ...,
        description="Create a new workflow graph with nodes and edges",
    ),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Create a new workflow graph.

    Accepts a workflow definition with nodes and edges.
    Validates that all referenced models exist in the database.
    """
    # Validate that all referenced models exist
    node_model_ids = _extract_model_ids(workflow)
    if node_model_ids:
        existing_ids = await _validate_model_ids_exist(node_model_ids, session)
        missing = [mid for mid in node_model_ids if mid not in existing_ids]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Models not found: {missing}",
            )

    # Ensure unique ID
    workflow_id = str(uuid.uuid4())

    # Serialize workflow to dict and return with ID
    workflow_dict = dict(workflow)
    workflow_dict["id"] = workflow_id
    return {"status": "created", "workflow": workflow_dict}
