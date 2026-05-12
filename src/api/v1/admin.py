from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.deps import CurrentUser, require_roles
from src.db import procedures as db
from src.models.admin import (
    SystemStats, StudentForAdmin, LecturerForAdmin, StudentBrief,
    SupervisorAssign, ActivityEntry, MessageStat,
    LecturerGroup, GroupMember,
)

router = APIRouter(prefix="/Admin", tags=["Admin"])

_admin_only = Depends(require_roles("Admin"))


def _row_to_student(row: dict) -> StudentForAdmin:
    return StudentForAdmin(
        UserId=row["userid"],
        FullName=row["fullname"],
        Email=row["email"],
        IndexNumber=row.get("indexnumber"),
        CreatedAt=row["createdat"],
        SupervisorId=row.get("supervisorid"),
        SupervisorName=row.get("supervisorname"),
        SupervisorEmail=row.get("supervisoremail"),
    )


def _row_to_lecturer(row: dict) -> LecturerForAdmin:
    return LecturerForAdmin(
        UserId=row["userid"],
        FullName=row["fullname"],
        Email=row["email"],
        CreatedAt=row["createdat"],
        StudentCount=row["studentcount"],
        GroupCount=row.get("groupcount", 0),
    )


@router.get("/Stats", response_model=SystemStats)
async def get_stats(_: CurrentUser = _admin_only):
    row = await db.get_system_stats()
    return SystemStats(
        StudentCount=row.get("studentcount", 0),
        LecturerCount=row.get("lecturercount", 0),
        AdminCount=row.get("admincount", 0),
        ProjectCount=row.get("projectcount", 0),
        ActiveProjectCount=row.get("activeprojectcount", 0),
        PendingProposalCount=row.get("pendingproposalcount", 0),
        FileCount=row.get("filecount", 0),
        UnassignedStudentCount=row.get("unassignedstudentcount", 0),
    )


@router.get("/Students", response_model=list[StudentForAdmin])
async def list_students(_: CurrentUser = _admin_only):
    rows = await db.get_students_for_admin()
    return [_row_to_student(r) for r in rows]


@router.get("/Lecturers", response_model=list[LecturerForAdmin])
async def list_lecturers(_: CurrentUser = _admin_only):
    rows = await db.get_lecturers_for_admin()
    return [_row_to_lecturer(r) for r in rows]


@router.get("/Lecturers/{lecturer_id}/Students", response_model=list[StudentBrief])
async def list_lecturer_students(lecturer_id: int, _: CurrentUser = _admin_only):
    rows = await db.get_lecturer_students(lecturer_id)
    return [
        StudentBrief(
            UserId=r["userid"],
            FullName=r["fullname"],
            Email=r["email"],
            IndexNumber=r.get("indexnumber"),
            CreatedAt=r["createdat"],
        )
        for r in rows
    ]


@router.get("/Lecturers/{lecturer_id}/Groups", response_model=list[LecturerGroup])
async def list_lecturer_groups(lecturer_id: int, _: CurrentUser = _admin_only):
    """All projects the lecturer supervises, each with its full member roster.
    A lecturer can have many groups; each group has its own members."""
    rows = await db.get_lecturer_groups(lecturer_id)
    by_id: dict[int, LecturerGroup] = {}
    for r in rows:
        pid = r["projectid"]
        if pid not in by_id:
            by_id[pid] = LecturerGroup(
                ProjectId=pid,
                ProjectTitle=r["projecttitle"],
                Description=r.get("description"),
                ProjectStatus=r["projectstatus"],
                GithubUrl=r.get("githuburl"),
                LecturerScore=r.get("lecturerscore"),
                CreatedAt=r["createdat"],
                Members=[],
            )
        # The LEFT JOIN can yield a row with NULL member columns when a project
        # has no members yet — skip those.
        if r.get("studentid") is not None:
            by_id[pid].Members.append(
                GroupMember(
                    StudentId=r["studentid"],
                    FullName=r["memberfullname"],
                    Email=r["memberemail"],
                    IndexNumber=r.get("memberindexnumber"),
                    IsLead=bool(r["islead"]),
                )
            )
    return list(by_id.values())


@router.patch("/Students/{student_id}/Supervisor", response_model=StudentForAdmin)
async def assign_supervisor(
    student_id: int,
    payload: SupervisorAssign,
    _: CurrentUser = _admin_only,
):
    try:
        row = await db.assign_supervisor(student_id, payload.LecturerId)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not row:
        raise HTTPException(status_code=404, detail="Student not found")
    return _row_to_student(row)


@router.get("/Activities", response_model=list[ActivityEntry])
async def list_activities(
    limit: int = Query(50, ge=1, le=200),
    _: CurrentUser = _admin_only,
):
    rows = await db.get_activity_feed(limit)
    return [
        ActivityEntry(
            Kind=r["kind"],
            ActorName=r.get("actorname"),
            TargetName=r.get("targetname"),
            Detail=r.get("detail"),
            ProjectTitle=r.get("projecttitle"),
            CreatedAt=r["createdat"],
        )
        for r in rows
    ]


@router.get("/MessageStats", response_model=list[MessageStat])
async def list_message_stats(_: CurrentUser = _admin_only):
    """Counts per (student, lecturer) DM pair. Never returns message bodies."""
    rows = await db.get_message_stats()
    return [
        MessageStat(
            StudentId=r["studentid"],
            StudentName=r["studentname"],
            LecturerId=r["lecturerid"],
            LecturerName=r["lecturername"],
            MessageCount=r["messagecount"],
            LastMessageAt=r["lastmessageat"],
        )
        for r in rows
    ]
