from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel

from src.models.project import ProjectDetailedOut
from src.models.submission import SubmissionOut


class MyStudent(BaseModel):
    UserId: int
    FullName: str
    Email: str
    IndexNumber: Optional[str] = None
    CreatedAt: datetime
    ProjectCount: int
    SubmissionCount: int
    LatestGithubUrl: Optional[str] = None


class StudentBasics(BaseModel):
    UserId: int
    FullName: str
    Email: str
    IndexNumber: Optional[str] = None
    CreatedAt: datetime


class SubmissionWithProject(SubmissionOut):
    LecturerFeedback: Optional[str] = None
    FeedbackAt: Optional[datetime] = None
    ProjectTitle: Optional[str] = None


class StudentDetail(BaseModel):
    Student: StudentBasics
    Projects: List[ProjectDetailedOut]
    Submissions: List[SubmissionWithProject]


class FeedbackUpdate(BaseModel):
    """Lecturer can set feedback, score, both, or neither (no-op).
    Send LecturerFeedback = "" to clear it. Send Score = -1 to clear it."""
    LecturerFeedback: Optional[str] = None
    Score: Optional[int] = None
