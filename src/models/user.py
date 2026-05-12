from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field

UserRole = Literal["Student", "Lecturer", "Admin"]


class UserRegister(BaseModel):
    FullName: str = Field(min_length=2, max_length=150)
    Email: EmailStr
    Password: str = Field(min_length=6, max_length=128)
    UserRole: UserRole
    IndexNumber: Optional[str] = Field(None, max_length=50)


class UserLogin(BaseModel):
    Email: EmailStr
    Password: str


class UserUpdate(BaseModel):
    """Partial update. Any field omitted is left unchanged.
    Send Password to change it (will be hashed server-side).
    Send IndexNumber = "" to clear it. UserRole is ignored unless caller is Admin."""
    FullName: Optional[str] = Field(None, min_length=2, max_length=150)
    Email: Optional[EmailStr] = None
    UserRole: Optional[UserRole] = None
    IndexNumber: Optional[str] = Field(None, max_length=50)
    Password: Optional[str] = Field(None, min_length=6, max_length=128)


class UserOut(BaseModel):
    UserId: int
    FullName: str
    Email: EmailStr
    UserRole: UserRole
    IndexNumber: Optional[str] = None


class UserDetailedOut(UserOut):
    CreatedAt: datetime
    SupervisorId: Optional[int] = None
    SupervisorName: Optional[str] = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    UserId: int
    UserRole: UserRole
