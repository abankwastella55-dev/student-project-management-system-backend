from fastapi import APIRouter, Depends, HTTPException, Path, status
from fastapi.security import OAuth2PasswordRequestForm
from typing import List, Literal
from pydantic import BaseModel

from src.api.deps import CurrentUser, get_current_user, require_roles
from src.core.security import hash_password, verify_password, create_access_token
from src.db import procedures as db
from src.models.user import UserRegister, UserLogin, UserUpdate, UserOut, UserDetailedOut, TokenOut

router = APIRouter(prefix="/UserAuth", tags=["UserAuth"])


class UnreadCounts(BaseModel):
    NewMessages: int
    NewMeetings: int
    NewTasks: int


@router.get("/Me/Unread", response_model=UnreadCounts)
async def get_my_unread(current: CurrentUser = Depends(get_current_user)):
    row = await db.get_unread_counts(current.user_id) or {}
    return UnreadCounts(
        NewMessages=row.get("newmessages", 0),
        NewMeetings=row.get("newmeetings", 0),
        NewTasks=row.get("newtasks", 0),
    )


_VALID_CATEGORIES = ("messages", "meetings", "tasks")


@router.post("/Me/MarkSeen/{category}", status_code=204)
async def mark_seen(
    category: Literal["messages", "meetings", "tasks"] = Path(...),
    current: CurrentUser = Depends(get_current_user),
):
    if category not in _VALID_CATEGORIES:
        raise HTTPException(status_code=400, detail="Invalid category")
    await db.mark_category_seen(current.user_id, category)
    return None


# ---------- AUTHENTICATION ----------

@router.post("/Register", response_model=UserOut, status_code=201)
async def register(payload: UserRegister):
    existing = await db.get_user_by_email(payload.Email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    if payload.IndexNumber:
        clash = await db.get_user_by_email_or_index(payload.IndexNumber)
        if clash:
            raise HTTPException(status_code=400, detail="Index number already in use")

    try:
        new_id = await db.register_user(
            payload.FullName,
            payload.Email,
            hash_password(payload.Password),
            payload.UserRole,
            payload.IndexNumber,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not register user: {e}")

    return UserOut(
        UserId=new_id,
        FullName=payload.FullName,
        Email=payload.Email,
        UserRole=payload.UserRole,
        IndexNumber=payload.IndexNumber,
    )


@router.post("/Login", response_model=TokenOut)
async def login(form: OAuth2PasswordRequestForm = Depends()):
    """
    OAuth2 password form: send `username` (email OR index number) and `password`
    as form-data. Returns a JWT access token.
    """
    user = await db.get_user_by_email_or_index(form.username)
    if not user or not verify_password(form.password, user["passwordhash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(user_id=user["userid"], user_role=user["userrole"])
    return TokenOut(
        access_token=token,
        UserId=user["userid"],
        UserRole=user["userrole"],
    )


# ---------- USER MANAGEMENT (CRUD) ----------

@router.get("/Profile", response_model=UserDetailedOut)
async def get_my_profile(current: CurrentUser = Depends(get_current_user)):
    user = await db.get_user_by_id(current.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserDetailedOut(
        UserId=user["userid"],
        FullName=user["fullname"],
        Email=user["email"],
        UserRole=user["userrole"],
        CreatedAt=user["createdat"],
        IndexNumber=user.get("indexnumber"),
        SupervisorId=user.get("supervisorid"),
        SupervisorName=user.get("supervisorname"),
    )


@router.get("/Lecturers", response_model=List[UserOut])
async def get_all_lecturers(_: CurrentUser = Depends(get_current_user)):
    """Any authenticated user can list lecturers (to select a supervisor)."""
    users = await db.get_all_users()
    return [
        UserOut(
            UserId=u["userid"],
            FullName=u["fullname"],
            Email=u["email"],
            UserRole=u["userrole"],
            IndexNumber=u["indexnumber"]
        )
        for u in users if u["userrole"] == "Lecturer"
    ]


@router.get("/", response_model=List[UserDetailedOut])
async def get_all_users(current: CurrentUser = Depends(require_roles("Admin"))):
    """Admin only: List all users."""
    users = await db.get_all_users()
    return [
        UserDetailedOut(
            UserId=u["userid"],
            FullName=u["fullname"],
            Email=u["email"],
            UserRole=u["userrole"],
            CreatedAt=u["createdat"],
            IndexNumber=u["indexnumber"]
        )
        for u in users
    ]


@router.get("/{user_id}", response_model=UserDetailedOut)
async def get_user_by_id(user_id: int, current: CurrentUser = Depends(get_current_user)):
    """Admin or Self: Get user details."""
    if current.role != "Admin" and current.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to view this user")

    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return UserDetailedOut(
        UserId=user["userid"],
        FullName=user["fullname"],
        Email=user["email"],
        UserRole=user["userrole"],
        CreatedAt=user["createdat"],
        IndexNumber=user.get("indexnumber"),
        SupervisorId=user.get("supervisorid"),
        SupervisorName=user.get("supervisorname"),
    )


@router.put("/{user_id}", response_model=UserDetailedOut)
async def update_user(user_id: int, payload: UserUpdate, current: CurrentUser = Depends(get_current_user)):
    """Admin or Self: Partial update of user details. Self-edit ignores UserRole.
    Send Password to change it. Send IndexNumber = "" to clear it."""
    if current.role != "Admin" and current.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to update this user")

    # Email uniqueness check (only if caller is changing email)
    if payload.Email is not None:
        existing = await db.get_user_by_email(payload.Email)
        if existing and existing["userid"] != user_id:
            raise HTTPException(status_code=400, detail="Email already in use")

    # Self-edit cannot change UserRole — only Admin can.
    role_value = payload.UserRole if current.role == "Admin" else None

    clear_index = payload.IndexNumber == ""
    index_value = None if clear_index else payload.IndexNumber

    # IndexNumber uniqueness check (only if caller is setting a new value)
    if index_value:
        clash = await db.get_user_by_email_or_index(index_value)
        if clash and clash["userid"] != user_id:
            raise HTTPException(status_code=400, detail="Index number already in use")

    password_hash = hash_password(payload.Password) if payload.Password else None

    updated = await db.update_user(
        user_id,
        full_name=payload.FullName,
        email=payload.Email,
        user_role=role_value,
        index_number=index_value,
        password_hash=password_hash,
        clear_index=clear_index,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="User not found")

    return UserDetailedOut(
        UserId=updated["userid"],
        FullName=updated["fullname"],
        Email=updated["email"],
        UserRole=updated["userrole"],
        CreatedAt=updated["createdat"],
        IndexNumber=updated["indexnumber"],
    )


@router.delete("/{user_id}", status_code=204)
async def delete_user(user_id: int, current: CurrentUser = Depends(require_roles("Admin"))):
    """Admin only: Delete a user."""
    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    await db.delete_user(user_id)
    return None
