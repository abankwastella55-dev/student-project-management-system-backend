from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import CurrentUser, require_roles
from src.db import procedures as db
from src.models.lecturer import (
    MyStudent, StudentBasics, StudentDetail, SubmissionWithProject,
)
from src.models.project import ProjectDetailedOut
from src.models.task import TaskOut
from src.models.meeting import MeetingOut


async def _ensure_supervises(lecturer: CurrentUser, student_id: int) -> dict:
    """Verify that the calling lecturer supervises the given student.
    Admin always allowed. Returns the student row. 403 if not."""
    student = await db.get_user_by_id(student_id)
    if not student or student.get("userrole") != "Student":
        raise HTTPException(status_code=404, detail="Student not found")
    if lecturer.role == "Admin":
        return student
    if student.get("supervisorid") != lecturer.user_id:
        raise HTTPException(status_code=403, detail="Student is not assigned to you")
    return student

router = APIRouter(prefix="/Lecturer", tags=["Lecturer"])

_lecturer_only = Depends(require_roles("Lecturer", "Admin"))


@router.get("/Students", response_model=list[MyStudent])
async def list_my_students(current: CurrentUser = _lecturer_only):
    rows = await db.get_my_students(current.user_id)
    return [
        MyStudent(
            UserId=r["userid"],
            FullName=r["fullname"],
            Email=r["email"],
            IndexNumber=r.get("indexnumber"),
            CreatedAt=r["createdat"],
            ProjectCount=r["projectcount"],
            SubmissionCount=r["submissioncount"],
            LatestGithubUrl=r.get("latestgithuburl"),
        )
        for r in rows
    ]


@router.get("/Students/{student_id}", response_model=StudentDetail)
async def get_student_detail(student_id: int, current: CurrentUser = _lecturer_only):
    try:
        result_sets = await db.get_student_detail_for_lecturer(current.user_id, student_id)
    except Exception as e:
        # sp_GetStudentDetailForLecturer THROWs 50201 if not assigned
        if "Student is not assigned to you" in str(e):
            raise HTTPException(status_code=403, detail="Student is not assigned to you")
        raise HTTPException(status_code=400, detail=str(e))

    if not result_sets or not result_sets[0]:
        raise HTTPException(status_code=404, detail="Student not found")

    student_row = result_sets[0][0]
    project_rows = result_sets[1] if len(result_sets) > 1 else []
    submission_rows = result_sets[2] if len(result_sets) > 2 else []

    return StudentDetail(
        Student=StudentBasics(
            UserId=student_row["userid"],
            FullName=student_row["fullname"],
            Email=student_row["email"],
            IndexNumber=student_row.get("indexnumber"),
            CreatedAt=student_row["createdat"],
        ),
        Projects=[
            ProjectDetailedOut(
                ProjectId=p["projectid"],
                ProjectTitle=p["projecttitle"],
                Description=p.get("description"),
                ProjectStatus=p["projectstatus"],
                SupervisorId=p.get("supervisorid"),
                GithubUrl=p.get("githuburl"),
                LecturerScore=p.get("lecturerscore"),
                LecturerReview=p.get("lecturerreview"),
                ScoredAt=p.get("scoredat"),
                CreatedAt=p["createdat"],
                SupervisorName=p.get("supervisorname"),
                SubmissionScoreSum=p.get("submissionscoresum") or 0,
                ScoredSubmissionCount=p.get("scoredsubmissioncount") or 0,
            )
            for p in project_rows
        ],
        Submissions=[
            SubmissionWithProject(
                SubmissionId=s["submissionid"],
                ProjectId=s["projectid"],
                StudentId=s["studentid"],
                FileUrl=s.get("fileurl"),
                SubmissionUrl=s.get("submissionurl"),
                Comments=s.get("comments"),
                LecturerFeedback=s.get("lecturerfeedback"),
                FeedbackAt=s.get("feedbackat"),
                Score=s.get("score"),
                VersionNumber=s["versionnumber"],
                CreatedAt=s["createdat"],
                ProjectTitle=s.get("projecttitle"),
            )
            for s in submission_rows
        ],
    )


@router.get("/Students/{student_id}/Tasks", response_model=list[TaskOut])
async def list_student_tasks(student_id: int, current: CurrentUser = _lecturer_only):
    """Read-only: tasks visible to this student (assigned to them or in their projects)."""
    await _ensure_supervises(current, student_id)
    rows = await db.get_tasks_for_user(student_id)
    return [
        TaskOut(
            TaskId=r["taskid"],
            ProjectId=r.get("projectid"),
            ProjectTitle=r.get("projecttitle"),
            AssignedToUserId=r.get("assignedtouserid"),
            TaskTitle=r["tasktitle"],
            TaskDescription=r.get("taskdescription"),
            TaskStatus=r["taskstatus"],
            SortOrder=r.get("sortorder"),
            CreatedAt=r["createdat"],
        )
        for r in rows
    ]


@router.get("/Students/{student_id}/Meetings", response_model=list[MeetingOut])
async def list_student_meetings(student_id: int, current: CurrentUser = _lecturer_only):
    """Read-only: meetings visible to this student (their 1-on-1s + their supervisor's cohort meetings)."""
    await _ensure_supervises(current, student_id)
    rows = await db.get_meetings_for_user(student_id, "Student")
    return [
        MeetingOut(
            MeetingId=r["meetingid"],
            LecturerId=r["lecturerid"],
            StudentId=r.get("studentid"),
            Title=r["title"],
            Description=r.get("description"),
            ScheduledAt=r["scheduledat"],
            CreatedAt=r["createdat"],
            LecturerName=r.get("lecturername"),
            StudentName=r.get("studentname"),
        )
        for r in rows
    ]
