from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class EvaluationCreate(BaseModel):
    ProjectId: int
    StudentId: int
    RubricId: int
    Score: float = Field(ge=0)
    Feedback: Optional[str] = None


class EvaluationUpdate(BaseModel):
    Score: float = Field(ge=0)
    Feedback: Optional[str] = None


class EvaluationOut(EvaluationCreate):
    EvaluationId: int
    CreatedAt: datetime


class EvaluationDetailedOut(EvaluationOut):
    CriteriaName: str
    MaxPoints: int
