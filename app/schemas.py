"""Pydantic schemas for the factory-stress-lab API."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class Priority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"


class Status(str, Enum):
    todo = "todo"
    in_progress = "in_progress"
    done = "done"


_STRIP_CONFIG = ConfigDict(str_strip_whitespace=True)


class _StringModel(BaseModel):
    model_config = _STRIP_CONFIG


class ProjectCreate(_StringModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)


class ProjectUpdate(_StringModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)


class ProjectRead(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    created_at: str
    updated_at: str


class TaskCreate(_StringModel):
    project_id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=500)
    priority: Priority
    status: Status
    due_date: Optional[datetime] = None


class TaskUpdate(_StringModel):
    project_id: Optional[int] = Field(default=None, ge=1)
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=500)
    priority: Optional[Priority] = None
    status: Optional[Status] = None
    due_date: Optional[datetime] = None


class TaskRead(BaseModel):
    id: int
    project_id: int
    title: str
    description: Optional[str] = None
    priority: Priority
    status: Status
    due_date: Optional[datetime] = None
    created_at: str
    updated_at: str
