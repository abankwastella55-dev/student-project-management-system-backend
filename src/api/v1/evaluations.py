from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status

from src.api.deps import CurrentUser, get_current_user, require_roles
from src.db import procedures as db
from src.models.evaluation import EvaluationCreate, EvaluationOut, EvaluationDetailedOut

router = APIRouter(prefix="/Evaluations", tags=["Evaluations"])


def _row_to_eval(row: dict) -> EvaluationOut:
    return EvaluationOut(
        EvaluationId=row["evaluationid"],
        ProjectId=row["projectid"],
        StudentId=row["studentid"],
        RubricId=row["rubricid"],
        Score=row["score"],
        Feedback=row.get("feedback"),
        CreatedAt=row["createdat"]
    )


def _row_to_detailed_eval(row: dict) -> EvaluationDetailedOut:
    return EvaluationDetailedOut(
        EvaluationId=row["evaluationid"],
        ProjectId=row["projectid"],
        StudentId=row["studentid"],
        RubricId=row["rubricid"],
        Score=row["score"],
        Feedback=row.get("feedback"),
        CreatedAt=row["createdat"],
        CriteriaName=row["criterianame"],
        MaxPoints=row["maxpoints"]
    )


@router.post("", response_model=EvaluationOut, status_code=201)
async def upsert_evaluation(
    payload: EvaluationCreate,
    _: CurrentUser = Depends(require_roles("Lecturer", "Admin")),
):
    """Create or Update an evaluation for a student on a specific rubric."""
    project = await db.get_project_by_id(payload.ProjectId)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    try:
        row = await db.upsert_evaluation(
            payload.ProjectId, payload.StudentId, payload.RubricId,
            payload.Score, payload.Feedback or "",
        )
        return _row_to_eval(row)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=List[EvaluationDetailedOut])
async def list_evaluations(
    ProjectId: Optional[int] = None,
    StudentId: Optional[int] = None,
    current: CurrentUser = Depends(get_current_user),
):
    """
    List evaluations.
    Lecturers/Admins can see all or filter.
    Students can only see their own evaluations.
    """
    if current.role == "Student":
        StudentId = current.user_id

    rows = await db.get_evaluations(ProjectId, StudentId)
    return [_row_to_detailed_eval(r) for r in rows]


@router.get("/{evaluation_id}", response_model=EvaluationOut)
async def get_evaluation(
    evaluation_id: int,
    current: CurrentUser = Depends(get_current_user)
):
    row = await db.get_evaluation_by_id(evaluation_id)
    if not row:
        raise HTTPException(status_code=404, detail="Evaluation not found")

    if current.role == "Student" and row["studentid"] != current.user_id:
        raise HTTPException(status_code=403, detail="Not authorized to view this evaluation")

    return _row_to_eval(row)


@router.delete("/{evaluation_id}", status_code=204)
async def delete_evaluation(
    evaluation_id: int,
    _: CurrentUser = Depends(require_roles("Lecturer", "Admin"))
):
    row = await db.get_evaluation_by_id(evaluation_id)
    if not row:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    await db.delete_evaluation(evaluation_id)
    return None
