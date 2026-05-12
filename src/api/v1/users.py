from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import CurrentUser, get_current_user
from src.db import procedures as db
from src.models.user import UserOut

router = APIRouter(prefix="/Users", tags=["Users"])


@router.get("/Profile", response_model=UserOut)
async def get_my_profile(current: CurrentUser = Depends(get_current_user)):
    user = await db.get_user_by_id(current.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserOut(
        UserId=user["userid"],
        FullName=user["fullname"],
        Email=user["email"],
        UserRole=user["userrole"],
    )
