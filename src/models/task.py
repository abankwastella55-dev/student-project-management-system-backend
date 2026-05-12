from datetime import datetime, date
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

TaskStatus = Literal["Pending", "InProgress", "Done"]


class TaskCreate(BaseModel):
    ProjectId: Optional[int] = None
    AssignedToUserId: Optional[int] = None
    TaskTitle: str = Field(min_length=2, max_length=200)
    TaskDescription: Optional[str] = None


class TaskUpdate(BaseModel):
    TaskStatus: TaskStatus
    TaskDescription: Optional[str] = None
    SortOrder: Optional[int] = None  # None = unchanged; -1 = clear; else set position within column


class TaskAssignToStudents(BaseModel):
    StudentIds: List[int] = Field(min_length=1)
    TaskTitle: str = Field(min_length=2, max_length=200)
    TaskDescription: Optional[str] = None


class TaskOut(BaseModel):
    TaskId: int
    ProjectId: Optional[int] = None
    AssignedToUserId: Optional[int] = None
    TaskTitle: str
    TaskDescription: Optional[str] = None
    TaskStatus: TaskStatus
    SortOrder: Optional[int] = None
    CreatedAt: datetime
    ProjectTitle: Optional[str] = None


class MilestoneCreate(BaseModel):
    ProjectId: int
    MilestoneTitle: str = Field(min_length=2, max_length=200)
    DueDate: date
