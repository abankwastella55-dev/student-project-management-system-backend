from datetime import datetime
from pydantic import BaseModel, Field


class RubricCreate(BaseModel):
    CriteriaName: str = Field(min_length=1, max_length=150)
    MaxPoints: int = Field(gt=0)


class RubricOut(RubricCreate):
    RubricId: int
    CreatedAt: datetime
