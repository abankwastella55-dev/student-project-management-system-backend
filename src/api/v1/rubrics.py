from typing import List
from fastapi import APIRouter, Depends, HTTPException, status

from src.api.deps import CurrentUser, require_roles
from src.db import procedures as db
from src.models.rubric import RubricCreate, RubricOut

router = APIRouter(prefix="/Rubrics", tags=["Rubrics"])


def _row_to_rubric(row: dict) -> RubricOut:
    return RubricOut(
        RubricId=row["rubricid"],
        CriteriaName=row["criterianame"],
        MaxPoints=row["maxpoints"],
        CreatedAt=row["createdat"],
    )


@router.post("", response_model=RubricOut, status_code=201)
async def create_rubric(
    payload: RubricCreate,
    _: CurrentUser = Depends(require_roles("Admin")),
):
    try:
        rubric_id = await db.create_rubric(payload.CriteriaName, payload.MaxPoints)
        return RubricOut(
            RubricId=rubric_id,
            CriteriaName=payload.CriteriaName,
            MaxPoints=payload.MaxPoints,
            CreatedAt=None  # Procedural call returns ID only, next read will fetch dates
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=List[RubricOut])
async def get_all_rubrics(_: CurrentUser = Depends(require_roles("Lecturer", "Admin"))):
    rows = await db.get_rubrics()
    return [_row_to_rubric(r) for r in rows]


@router.get("/{rubric_id}", response_model=RubricOut)
async def get_rubric(rubric_id: int, _: CurrentUser = Depends(require_roles("Lecturer", "Admin"))):
    row = await db.get_rubric_by_id(rubric_id)
    if not row:
        raise HTTPException(status_code=404, detail="Rubric not found")
    return _row_to_rubric(row)


@router.put("/{rubric_id}", response_model=RubricOut)
async def update_rubric(
    rubric_id: int,
    payload: RubricCreate,
    _: CurrentUser = Depends(require_roles("Admin")),
):
    updated = await db.update_rubric(rubric_id, payload.CriteriaName, payload.MaxPoints)
    if not updated:
        raise HTTPException(status_code=404, detail="Rubric not found")
    return _row_to_rubric(updated)


@router.delete("/{rubric_id}", status_code=204)
async def delete_rubric(rubric_id: int, _: CurrentUser = Depends(require_roles("Admin"))):
    row = await db.get_rubric_by_id(rubric_id)
    if not row:
        raise HTTPException(status_code=404, detail="Rubric not found")
    await db.delete_rubric(rubric_id)
    return None
