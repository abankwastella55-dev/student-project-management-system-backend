from fastapi import APIRouter, Depends, HTTPException, status

from src.api.deps import CurrentUser, get_current_user, require_roles
from src.db import procedures as db
from src.models.message import MessageCreate, MessageUpdate, MessageOut

router = APIRouter(prefix="/Messages", tags=["Messages"])


def _row_to_msg(row: dict) -> MessageOut:
    return MessageOut(
        MessageId=row["messageid"],
        SenderId=row["senderid"],
        ProjectId=row.get("projectid"),
        RecipientId=row.get("recipientid"),
        SupervisorGroupId=row.get("supervisorgroupid"),
        Content=row["content"],
        CreatedAt=row["createdat"],
    )


@router.post("", status_code=201)
async def send_message(
    payload: MessageCreate,
    current: CurrentUser = Depends(get_current_user),
):
    # If it's a project group message, ensure user is a project member
    if payload.ProjectId is not None:
        is_member = await db.is_project_member(payload.ProjectId, current.user_id)
        if not is_member:
            raise HTTPException(status_code=403, detail="Not a member of this project")

    # Supervisor-group authorisation is enforced inside sp_SendMessage (THROW 50301/50302).
    try:
        msg_id = await db.send_message(
            current.user_id,
            payload.ProjectId,
            payload.RecipientId,
            payload.Content,
            supervisor_group_id=payload.SupervisorGroupId,
        )
    except Exception as e:
        msg = str(e)
        if "Sender is not part of this supervisor group" in msg:
            raise HTTPException(status_code=403, detail="Not a member of this supervisor group")
        if "SupervisorGroupId does not refer to a Lecturer" in msg:
            raise HTTPException(status_code=400, detail="Supervisor group target must be a Lecturer")
        raise HTTPException(status_code=400, detail=msg)
    return {"MessageId": msg_id}


@router.get("", response_model=list[MessageOut])
async def list_all_messages(current: CurrentUser = Depends(require_roles("Admin"))):
    """Admin only: List all messages across the system."""
    rows = await db.get_messages()
    return [_row_to_msg(r) for r in rows]


@router.get("/Project/{project_id}", response_model=list[MessageOut])
async def get_history(
    project_id: int,
    current: CurrentUser = Depends(get_current_user),
):
    project = await db.get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    is_member = await db.is_project_member(project_id, current.user_id)
    if not is_member and current.role != "Admin":
        raise HTTPException(status_code=403, detail="Not a member of this project")

    rows = await db.get_chat_history(project_id)
    return [_row_to_msg(r) for r in rows]


@router.get("/Direct/{user_id}", response_model=list[MessageOut])
async def get_direct_history(
    user_id: int,
    current: CurrentUser = Depends(get_current_user),
):
    """DM history between the current user and the given user."""
    rows = await db.get_direct_messages(current.user_id, user_id)
    return [_row_to_msg(r) for r in rows]


@router.get("/Supervisor/{lecturer_id}", response_model=list[MessageOut])
async def get_supervisor_group_history(
    lecturer_id: int,
    current: CurrentUser = Depends(get_current_user),
):
    """Cohort chat between a lecturer and all their assigned students.
    Caller must be the lecturer themselves or an assigned student
    (enforced by sp_GetSupervisorGroupMessages)."""
    try:
        rows = await db.get_supervisor_group_messages(lecturer_id, current.user_id)
    except Exception as e:
        msg = str(e)
        if "not a member of this supervisor group" in msg.lower():
            raise HTTPException(status_code=403, detail="Not a member of this supervisor group")
        if "LecturerId does not refer to a Lecturer" in msg:
            raise HTTPException(status_code=400, detail="LecturerId is not a Lecturer")
        raise HTTPException(status_code=400, detail=msg)
    return [_row_to_msg(r) for r in rows]


@router.get("/{message_id}", response_model=MessageOut)
async def get_message(
    message_id: int,
    current: CurrentUser = Depends(get_current_user),
):
    msg = await db.get_message_by_id(message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")

    # Check permission: sender, recipient, or admin
    if current.role != "Admin" and current.user_id != msg["senderid"] and current.user_id != msg.get("recipientid"):
        # If it's a project message, check if user is a member
        if msg.get("projectid"):
            is_member = await db.is_project_member(msg["projectid"], current.user_id)
            if not is_member:
                raise HTTPException(status_code=403, detail="Not authorized to view this message")
        else:
            raise HTTPException(status_code=403, detail="Not authorized to view this message")

    return _row_to_msg(msg)


@router.put("/{message_id}", response_model=MessageOut)
async def update_message(
    message_id: int,
    payload: MessageUpdate,
    current: CurrentUser = Depends(get_current_user),
):
    msg = await db.get_message_by_id(message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")

    if msg["senderid"] != current.user_id:
        raise HTTPException(status_code=403, detail="Only the sender can edit this message")

    updated = await db.update_message(message_id, payload.Content)
    return _row_to_msg(updated)


@router.delete("/{message_id}", status_code=204)
async def delete_message(
    message_id: int,
    current: CurrentUser = Depends(get_current_user),
):
    msg = await db.get_message_by_id(message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")

    if current.role != "Admin" and msg["senderid"] != current.user_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this message")

    await db.delete_message(message_id)
    return None
