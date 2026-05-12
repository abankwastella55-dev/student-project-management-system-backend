from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class SubmissionCreate(BaseModel):
    ProjectId: int
    SubmissionUrl: Optional[str] = Field(None, max_length=500)
    Comments: Optional[str] = None


class SubmissionUpdate(BaseModel):
    SubmissionUrl: Optional[str] = Field(None, max_length=500)
    Comments: Optional[str] = None


class SubmissionOut(BaseModel):
    SubmissionId: int
    ProjectId: int
    StudentId: int
    FileUrl: Optional[str] = None
    SubmissionUrl: Optional[str] = None
    Comments: Optional[str] = None
    LecturerFeedback: Optional[str] = None
    FeedbackAt: Optional[datetime] = None
    Score: Optional[int] = None
    VersionNumber: int
    CreatedAt: datetime
