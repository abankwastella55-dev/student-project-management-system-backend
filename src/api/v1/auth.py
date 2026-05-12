from fastapi import APIRouter, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi import Depends

from src.core.security import hash_password, verify_password, create_access_token
from src.db import procedures as db
from src.models.user import UserRegister, TokenOut, UserOut

router = APIRouter(prefix="/Auth", tags=["Auth"])


@router.post("/Register", response_model=UserOut, status_code=201)
async def register(payload: UserRegister):
    existing = await db.get_user_by_email(payload.Email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    try:
        new_id = await db.register_user(
            payload.FullName,
            payload.Email,
            hash_password(payload.Password),
            payload.UserRole,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not register user: {e}")

    return UserOut(
        UserId=new_id,
        FullName=payload.FullName,
        Email=payload.Email,
        UserRole=payload.UserRole,
    )


@router.post("/Login", response_model=TokenOut)
async def login(form: OAuth2PasswordRequestForm = Depends()):
    """
    OAuth2 password form: send `username` (email) and `password` as form-data.
    Returns a JWT access token.
    """
    user = await db.get_user_by_email(form.username)
    if not user or not verify_password(form.password, user["passwordhash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(user_id=user["userid"], user_role=user["userrole"])
    return TokenOut(
        access_token=token,
        UserId=user["userid"],
        UserRole=user["userrole"],
    )
