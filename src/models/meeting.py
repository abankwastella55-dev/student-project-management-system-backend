from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class MeetingCreate(BaseModel):
    StudentId: Optional[int] = None  # None = whole cohort
    Title: str = Field(min_length=2, max_length=200)
    Description: Optional[str] = None
    ScheduledAt: datetime


class MeetingOut(BaseModel):
    MeetingId: int
    LecturerId: int
    StudentId: Optional[int] = None
    Title: str
    Description: Optional[str] = None
    ScheduledAt: datetime
    CreatedAt: datetime
    LecturerName: Optional[str] = None
    StudentName: Optional[str] = None
