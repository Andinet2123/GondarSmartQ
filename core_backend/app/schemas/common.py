"""Shared pagination and status update schemas."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class StatusUpdateRequest(BaseModel):
    """Request body for soft-activating or deactivating a resource."""

    is_active: bool = Field(..., description="Target active status flag.")


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated list response."""

    items: list[T]
    total: int = Field(..., ge=0, description="Total matching records.")
    skip: int = Field(..., ge=0, description="Offset applied to query.")
    limit: int = Field(..., ge=1, description="Maximum items returned per page.")
