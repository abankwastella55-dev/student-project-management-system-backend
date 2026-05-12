from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class SystemStats(BaseModel):
    StudentCount: int
    LecturerCount: int
    AdminCount: int
    ProjectCount: int
    ActiveProjectCount: int
    PendingProposalCount: int
    FileCount: int
    UnassignedStudentCount: int


class StudentForAdmin(BaseModel):
    UserId: int
    FullName: str
    Email: str
    IndexNumber: Optional[str] = None
    CreatedAt: datetime
    SupervisorId: Optional[int] = None
    SupervisorName: Optional[str] = None
    SupervisorEmail: Optional[str] = None


class LecturerForAdmin(BaseModel):
    UserId: int
    FullName: str
    Email: str
    CreatedAt: datetime
    StudentCount: int  # Users.SupervisorId = lecturer (admin-managed assignment)
    GroupCount: int    # number of Projects where SupervisorId = lecturer


class StudentBrief(BaseModel):
    UserId: int
    FullName: str
    Email: str
    IndexNumber: Optional[str] = None
    CreatedAt: datetime


class GroupMember(BaseModel):
    """One student inside a lecturer's group (project)."""
    StudentId: int
    FullName: str
    Email: str
    IndexNumber: Optional[str] = None
    IsLead: bool


class LecturerGroup(BaseModel):
    """A project supervised by a lecturer, with its full member roster."""
    ProjectId: int
    ProjectTitle: str
    Description: Optional[str] = None
    ProjectStatus: str
    GithubUrl: Optional[str] = None
    LecturerScore: Optional[int] = None
    CreatedAt: datetime
    Members: list[GroupMember] = []


class SupervisorAssign(BaseModel):
    LecturerId: Optional[int] = None  # null/None to unassign


class ActivityEntry(BaseModel):
    Kind: str  # project_created | project_status | file_upload
    ActorName: Optional[str] = None
    TargetName: Optional[str] = None
    Detail: Optional[str] = None
    ProjectTitle: Optional[str] = None
    CreatedAt: datetime


class MessageStat(BaseModel):
    StudentId: int
    StudentName: str
    LecturerId: int
    LecturerName: str
    MessageCount: int
    LastMessageAt: datetime
