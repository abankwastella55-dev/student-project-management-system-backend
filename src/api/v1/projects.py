from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.deps import CurrentUser, get_current_user, require_roles
from src.db import procedures as db
from src.models.project import (
    ProjectCreate, ProjectOut, ProjectStatusUpdate, ProjectMemberAdd,
    ProjectDetailedOut, ProjectMemberOut, GithubUrlUpdate, ProjectDetailsUpdate,
    ProjectScoreUpdate,
)

router = APIRouter(prefix="/Projects", tags=["Projects"])


def _row_to_project(row: dict) -> ProjectOut:
    return ProjectOut(
        ProjectId=row["projectid"],
        ProjectTitle=row["projecttitle"],
        Description=row.get("description"),
        ProjectStatus=row["projectstatus"],
        SupervisorId=row.get("supervisorid"),
        GithubUrl=row.get("githuburl"),
        LecturerScore=row.get("lecturerscore"),
        LecturerReview=row.get("lecturerreview"),
        ScoredAt=row.get("scoredat"),
        CreatedAt=row["createdat"],
    )


def _row_to_project_detailed(row: dict) -> ProjectDetailedOut:
    return ProjectDetailedOut(
        ProjectId=row["projectid"],
        ProjectTitle=row["projecttitle"],
        Description=row.get("description"),
        ProjectStatus=row["projectstatus"],
        SupervisorId=row.get("supervisorid"),
        GithubUrl=row.get("githuburl"),
        LecturerScore=row.get("lecturerscore"),
        LecturerReview=row.get("lecturerreview"),
        ScoredAt=row.get("scoredat"),
        CreatedAt=row["createdat"],
        SupervisorName=row.get("supervisorname"),
        SupervisorEmail=row.get("supervisoremail"),
        SubmissionScoreSum=row.get("submissionscoresum") or 0,
        ScoredSubmissionCount=row.get("scoredsubmissioncount") or 0,
    )


def _row_to_member(row: dict) -> ProjectMemberOut:
    return ProjectMemberOut(
        MembershipId=row["membershipid"],
        ProjectId=row["projectid"],
        StudentId=row["studentid"],
        IsLead=bool(row["islead"]),
        FullName=row["fullname"],
        Email=row["email"],
        IndexNumber=row.get("indexnumber"),
    )


@router.post("/Propose", response_model=ProjectOut, status_code=201)
async def propose_project(
    payload: ProjectCreate,
    current: CurrentUser = Depends(require_roles("Student")),
):
    try:
        new_id = await db.submit_proposal(
            payload.ProjectTitle, payload.Description or "",
            payload.SupervisorId, current.user_id,
            payload.GithubUrl
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    row = await db.get_project_by_id(new_id)
    return _row_to_project(row)


@router.get("", response_model=list[ProjectOut])
async def list_projects(
    status: Optional[str] = Query(None),
    _: CurrentUser = Depends(get_current_user),
):
    rows = await db.get_projects(status)
    return [_row_to_project(r) for r in rows]


@router.get("/Mine", response_model=list[ProjectDetailedOut])
async def list_my_projects(current: CurrentUser = Depends(get_current_user)):
    """Projects the current user is a member of (for students)."""
    rows = await db.get_my_projects(current.user_id)
    return [_row_to_project_detailed(r) for r in rows]


@router.get("/Supervised", response_model=list[ProjectDetailedOut])
async def list_supervised_projects(
    current: CurrentUser = Depends(require_roles("Lecturer", "Admin")),
):
    """Projects the current lecturer supervises."""
    rows = await db.get_supervised_projects(current.user_id)
    return [_row_to_project_detailed(r) for r in rows]


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: int, _: CurrentUser = Depends(get_current_user)):
    row = await db.get_project_by_id(project_id)
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")
    return _row_to_project(row)


@router.get("/{project_id}/Members", response_model=list[ProjectMemberOut])
async def list_project_members(
    project_id: int,
    current: CurrentUser = Depends(get_current_user),
):
    project = await db.get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    is_member = await db.is_project_member(project_id, current.user_id)
    is_supervisor = (
        current.role == "Lecturer" and project.get("supervisorid") == current.user_id
    )
    if not is_member and not is_supervisor and current.role != "Admin":
        raise HTTPException(status_code=403, detail="Not a member of this project")
    rows = await db.get_project_members(project_id)
    return [_row_to_member(r) for r in rows]


@router.patch("/{project_id}/Github", response_model=ProjectOut)
async def update_github_url(
    project_id: int,
    payload: GithubUrlUpdate,
    current: CurrentUser = Depends(get_current_user),
):
    project = await db.get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    is_member = await db.is_project_member(project_id, current.user_id)
    if not is_member and current.role != "Admin":
        raise HTTPException(status_code=403, detail="Not authorized to edit this project")
    row = await db.update_project_github(project_id, payload.GithubUrl)
    return _row_to_project(row)


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project_details(
    project_id: int,
    payload: ProjectDetailsUpdate,
    current: CurrentUser = Depends(get_current_user),
):
    """Edit a project's title, description, and/or GitHub URL.
    Any field omitted is left unchanged. Send GithubUrl="" to clear it.
    Allowed for project members or Admin."""
    project = await db.get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    is_member = await db.is_project_member(project_id, current.user_id)
    if not is_member and current.role != "Admin":
        raise HTTPException(status_code=403, detail="Not authorized to edit this project")

    clear_github = payload.GithubUrl == ""
    github_value = None if clear_github else payload.GithubUrl
    row = await db.update_project_details(
        project_id,
        project_title=payload.ProjectTitle,
        description=payload.Description,
        github_url=github_value,
        clear_github=clear_github,
    )
    return _row_to_project(row)


@router.patch("/{project_id}/Score", response_model=ProjectOut)
async def update_project_score(
    project_id: int,
    payload: ProjectScoreUpdate,
    current: CurrentUser = Depends(get_current_user),
):
    """Lecturer awards an overall score (0-100) and/or general review on a
    project. Only the supervising lecturer or Admin may set this.
    Send LecturerScore = -1 to clear it; send LecturerReview = "" to clear it.
    Omit a field to leave it unchanged."""
    project = await db.get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    is_supervisor = (
        current.role == "Lecturer" and project.get("supervisorid") == current.user_id
    )
    if current.role != "Admin" and not is_supervisor:
        raise HTTPException(status_code=403, detail="Only the supervising lecturer can score this project")

    clear_score = payload.LecturerScore == -1
    score_value = None if clear_score else payload.LecturerScore
    if score_value is not None and not (0 <= score_value <= 100):
        raise HTTPException(status_code=400, detail="Score must be between 0 and 100, or -1 to clear")

    clear_review = payload.LecturerReview == ""
    review_value = None if clear_review else payload.LecturerReview

    row = await db.update_project_score(
        project_id,
        score=score_value,
        review=review_value,
        clear_score=clear_score,
        clear_review=clear_review,
    )
    return _row_to_project(row)


@router.patch("/{project_id}/Status", response_model=ProjectOut)
async def update_project_status(
    project_id: int,
    payload: ProjectStatusUpdate,
    _: CurrentUser = Depends(require_roles("Lecturer", "Admin")),
):
    row = await db.get_project_by_id(project_id)
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")

    try:
        await db.update_project_status(project_id, payload.ProjectStatus)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    row = await db.get_project_by_id(project_id)
    return _row_to_project(row)


@router.delete("/{project_id}", status_code=204)
async def delete_project(
    project_id: int,
    _: CurrentUser = Depends(require_roles("Admin")),
):
    row = await db.get_project_by_id(project_id)
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")
    await db.delete_project(project_id)


@router.post("/{project_id}/Members", status_code=201)
async def add_member(
    project_id: int,
    payload: ProjectMemberAdd,
    _: CurrentUser = Depends(require_roles("Lecturer", "Admin")),
):
    row = await db.get_project_by_id(project_id)
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        await db.assign_project_member(project_id, payload.StudentId, payload.IsLead)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"detail": "Member added"}
