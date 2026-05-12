from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

ProjectStatus = Literal["Proposed", "Approved", "Rejected", "Active", "Completed"]


class ProjectCreate(BaseModel):
    ProjectTitle: str = Field(min_length=3, max_length=200)
    Description: Optional[str] = None
    SupervisorId: int
    GithubUrl: Optional[str] = None


class ProjectStatusUpdate(BaseModel):
    ProjectStatus: ProjectStatus


class ProjectOut(BaseModel):
    ProjectId: int
    ProjectTitle: str
    Description: Optional[str] = None
    ProjectStatus: ProjectStatus
    SupervisorId: Optional[int] = None
    GithubUrl: Optional[str] = None
    LecturerScore: Optional[int] = None
    LecturerReview: Optional[str] = None
    ScoredAt: Optional[datetime] = None
    CreatedAt: datetime


class ProjectMemberAdd(BaseModel):
    StudentId: int
    IsLead: bool = False


class ProjectDetailedOut(ProjectOut):
    SupervisorName: Optional[str] = None
    SupervisorEmail: Optional[str] = None
    SubmissionScoreSum: int = 0  # Sum of all submission Scores for this project (0 if none scored)
    ScoredSubmissionCount: int = 0  # How many submissions have been scored


class ProjectMemberOut(BaseModel):
    MembershipId: int
    ProjectId: int
    StudentId: int
    IsLead: bool
    FullName: str
    Email: str
    IndexNumber: Optional[str] = None


class GithubUrlUpdate(BaseModel):
    GithubUrl: Optional[str] = Field(None, max_length=500)


class ProjectDetailsUpdate(BaseModel):
    """Partial update for a project. Any field omitted is left unchanged.
    To clear the GitHub URL, send GithubUrl = "" (empty string)."""
    ProjectTitle: Optional[str] = Field(None, min_length=3, max_length=200)
    Description: Optional[str] = None
    GithubUrl: Optional[str] = Field(None, max_length=500)


class ProjectScoreUpdate(BaseModel):
    """Lecturer awards (or clears) a score and overall review on a project.
    Send LecturerScore = -1 or LecturerReview = "" to clear that field."""
    LecturerScore: Optional[int] = Field(None, ge=-1, le=100)
    LecturerReview: Optional[str] = None
