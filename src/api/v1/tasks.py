from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import CurrentUser, get_current_user, require_roles
from src.db import procedures as db
from src.models.task import (
    TaskCreate, TaskUpdate, TaskOut, TaskAssignToStudents, MilestoneCreate,
)

router = APIRouter(tags=["Tasks"])


def _row_to_task(row: dict) -> TaskOut:
    return TaskOut(
        TaskId=row["taskid"],
        ProjectId=row.get("projectid"),
        AssignedToUserId=row.get("assignedtouserid"),
        TaskTitle=row["tasktitle"],
        TaskDescription=row.get("taskdescription"),
        TaskStatus=row["taskstatus"],
        SortOrder=row.get("sortorder"),
        CreatedAt=row["createdat"],
        ProjectTitle=row.get("projecttitle"),
    )


@router.post("/Tasks", response_model=TaskOut, status_code=201)
async def create_task(
    payload: TaskCreate,
    _: CurrentUser = Depends(require_roles("Lecturer", "Admin")),
):
    if payload.ProjectId is not None:
        project = await db.get_project_by_id(payload.ProjectId)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

    try:
        task_id = await db.create_task(
            payload.ProjectId, payload.AssignedToUserId,
            payload.TaskTitle, payload.TaskDescription or "",
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    rows = await db.get_tasks_for_user(payload.AssignedToUserId or 0)
    for r in rows:
        if r["taskid"] == task_id:
            return _row_to_task(r)
    # Fallback: minimal echo if we can't pull it back through the user view
    return TaskOut(
        TaskId=task_id,
        ProjectId=payload.ProjectId,
        AssignedToUserId=payload.AssignedToUserId,
        TaskTitle=payload.TaskTitle,
        TaskDescription=payload.TaskDescription,
        TaskStatus="Pending",
        CreatedAt=__import__("datetime").datetime.utcnow(),
    )


@router.post("/Tasks/Assign", response_model=list[TaskOut], status_code=201)
async def assign_task_to_students(
    payload: TaskAssignToStudents,
    current: CurrentUser = Depends(require_roles("Lecturer", "Admin")),
):
    """Create a task copy for each student in StudentIds. The lecturer must
    supervise every listed student (Admin bypasses this check). Tasks have no
    ProjectId — they're a direct lecturer-to-student assignment."""
    if not payload.StudentIds:
        raise HTTPException(status_code=400, detail="StudentIds is required")

    if current.role != "Admin":
        for sid in payload.StudentIds:
            stu = await db.get_user_by_id(sid)
            if not stu or stu.get("userrole") != "Student":
                raise HTTPException(status_code=400, detail=f"User {sid} is not a Student")
            if stu.get("supervisorid") != current.user_id:
                raise HTTPException(
                    status_code=403,
                    detail=f"Student {sid} is not assigned to you",
                )

    created: list[TaskOut] = []
    for sid in payload.StudentIds:
        try:
            task_id = await db.create_task(
                None, sid, payload.TaskTitle, payload.TaskDescription or "",
            )
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
        created.append(
            TaskOut(
                TaskId=task_id,
                ProjectId=None,
                AssignedToUserId=sid,
                TaskTitle=payload.TaskTitle,
                TaskDescription=payload.TaskDescription,
                TaskStatus="Pending",
                CreatedAt=__import__("datetime").datetime.utcnow(),
            )
        )
    return created


@router.get("/Tasks/Mine", response_model=list[TaskOut])
async def my_tasks(current: CurrentUser = Depends(get_current_user)):
    """All tasks visible to me: ones I'm assigned, ones on projects I belong
    to, and (for lecturers) ones on projects I supervise."""
    rows = await db.get_tasks_for_user(current.user_id)
    return [_row_to_task(r) for r in rows]


@router.get("/Projects/{project_id}/Tasks", response_model=list[TaskOut])
async def list_tasks(project_id: int, _: CurrentUser = Depends(get_current_user)):
    project = await db.get_project_by_id(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    rows = await db.get_tasks_by_project(project_id)
    return [_row_to_task(r) for r in rows]


@router.put("/Tasks/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: int,
    payload: TaskUpdate,
    current: CurrentUser = Depends(get_current_user),
):
    """Update task status (and optionally description). Allowed for: the
    assignee, members of the task's project, the project's supervisor, or Admin."""
    task = await db.get_task_by_id(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if current.role != "Admin":
        allowed = task.get("assignedtouserid") == current.user_id
        if not allowed and task.get("projectid"):
            project = await db.get_project_by_id(task["projectid"])
            if project:
                if project.get("supervisorid") == current.user_id:
                    allowed = True
                elif await db.is_project_member(task["projectid"], current.user_id):
                    allowed = True
        if not allowed:
            raise HTTPException(status_code=403, detail="Not authorized to update this task")

    try:
        await db.update_task_status(
            task_id,
            payload.TaskStatus,
            payload.TaskDescription,
            payload.SortOrder,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    updated = await db.get_task_by_id(task_id)
    if not updated:
        raise HTTPException(status_code=500, detail="Task disappeared after update")
    return _row_to_task(updated)


@router.post("/Milestones", status_code=201)
async def create_milestone(
    payload: MilestoneCreate,
    _: CurrentUser = Depends(require_roles("Lecturer", "Admin")),
):
    project = await db.get_project_by_id(payload.ProjectId)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        milestone_id = await db.set_milestone(
            payload.ProjectId, payload.MilestoneTitle, payload.DueDate
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"MilestoneId": milestone_id}
