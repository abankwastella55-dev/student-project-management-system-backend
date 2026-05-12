from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import CurrentUser, get_current_user, require_roles
from src.db import procedures as db
from src.models.meeting import MeetingCreate, MeetingOut

router = APIRouter(prefix="/Meetings", tags=["Meetings"])


def _row_to_meeting(row: dict) -> MeetingOut:
    return MeetingOut(
        MeetingId=row["meetingid"],
        LecturerId=row["lecturerid"],
        StudentId=row.get("studentid"),
        Title=row["title"],
        Description=row.get("description"),
        ScheduledAt=row["scheduledat"],
        CreatedAt=row["createdat"],
        LecturerName=row.get("lecturername"),
        StudentName=row.get("studentname"),
    )


@router.post("", response_model=MeetingOut, status_code=201)
async def create_meeting(
    payload: MeetingCreate,
    current: CurrentUser = Depends(require_roles("Lecturer", "Admin")),
):
    """Lecturer schedules a meeting. StudentId omitted/null means it's for
    the whole cohort (every student supervised by this lecturer)."""
    try:
        row = await db.create_meeting(
            current.user_id,
            payload.StudentId,
            payload.Title,
            payload.Description,
            payload.ScheduledAt,
        )
    except Exception as e:
        msg = str(e)
        if "Student is not assigned to this lecturer" in msg:
            raise HTTPException(status_code=403, detail="Student is not assigned to you")
        if "LecturerId is not a Lecturer" in msg:
            raise HTTPException(status_code=400, detail="Caller is not a Lecturer")
        raise HTTPException(status_code=400, detail=msg)
    return _row_to_meeting(row)


@router.get("/Mine", response_model=list[MeetingOut])
async def my_meetings(current: CurrentUser = Depends(get_current_user)):
    """Meetings the caller can see:
    - Lecturer: every meeting they scheduled
    - Student: their 1-on-1s + cohort meetings from their supervisor
    """
    rows = await db.get_meetings_for_user(current.user_id, current.role)
    return [_row_to_meeting(r) for r in rows]
