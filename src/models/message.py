from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, model_validator


class MessageCreate(BaseModel):
    ProjectId: Optional[int] = None
    RecipientId: Optional[int] = None
    SupervisorGroupId: Optional[int] = None
    Content: str = Field(min_length=1)

    @model_validator(mode="after")
    def at_least_one_target(self):
        if self.ProjectId is None and self.RecipientId is None and self.SupervisorGroupId is None:
            raise ValueError("ProjectId, RecipientId, or SupervisorGroupId is required")
        return self


class MessageUpdate(BaseModel):
    Content: str = Field(min_length=1)


class MessageOut(BaseModel):
    MessageId: int
    SenderId: int
    ProjectId: Optional[int] = None
    RecipientId: Optional[int] = None
    SupervisorGroupId: Optional[int] = None
    Content: str
    CreatedAt: datetime
