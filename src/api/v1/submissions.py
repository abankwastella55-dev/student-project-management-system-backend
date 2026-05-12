import os
import shutil
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status

from pydantic import BaseModel

from src.api.deps import CurrentUser, get_current_user, require_roles
from src.db import procedures as db
from src.models.submission import SubmissionOut
from src.core.config import settings


class FeedbackUpdate(BaseModel):
    """Send LecturerFeedback = "" to clear it. Send Score = -1 to clear it.
    Omit a field to leave it unchanged."""
    LecturerFeedback: Optional[str] = None
    Score: Optional[int] = None

router = APIRouter(prefix="/Submissions", tags=["Submissions"])

# Ensure upload directory exists
if not os.path.exists(settings.UPLOAD_DIR):
    os.makedirs(settings.UPLOAD_DIR)

def _row_to_sub(row: dict) -> SubmissionOut:
    return SubmissionOut(
        SubmissionId=row["submissionid"],
        ProjectId=row["projectid"],
        StudentId=row["studentid"],
        FileUrl=row.get("fileurl"),
        SubmissionUrl=row.get("submissionurl"),
        Comments=row.get("comments"),
        LecturerFeedback=row.get("lecturerfeedback"),
        FeedbackAt=row.get("feedbackat"),
        Score=row.get("score"),
        VersionNumber=row["versionnumber"],
        CreatedAt=row["createdat"],
    )

@router.post("", response_model=SubmissionOut, status_code=201)
async def create_submission(
    ProjectId: int = Form(...),
    SubmissionUrl: Optional[str] = Form(None),
    Comments: Optional[str] = Form(None),
    file_upload: Optional[UploadFile] = File(None),
    current: CurrentUser = Depends(require_roles("Student")),
):
    """
    Create a new submission. Supports uploading a file AND/OR providing a URL (e.g. GitHub).
    Saved files are stored in the 'uploads/' directory.
    """
    project = await db.get_project_by_id(ProjectId)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    is_member = await db.is_project_member(ProjectId, current.user_id)
    if not is_member:
        raise HTTPException(status_code=403, detail="You are not a member of this project")

    file_url = None
    if file_upload and file_upload.filename:
        # Save file to UPLOAD_DIR
        filename = f"p{ProjectId}_u{current.user_id}_{file_upload.filename}"
        filepath = os.path.join(settings.UPLOAD_DIR, filename)
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(file_upload.file, buffer)
        file_url = filename

    try:
        result = await db.create_submission(
            ProjectId, current.user_id, file_url, SubmissionUrl, Comments
        )
        full_row = await db.get_submission_by_id(result["submissionid"])
        return _row_to_sub(full_row)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("", response_model=List[SubmissionOut])
async def list_submissions(
    ProjectId: Optional[int] = None,
    current: CurrentUser = Depends(get_current_user)
):
    """List submissions. Students must provide ProjectId and be members. Admins can see all."""
    if ProjectId:
        is_member = await db.is_project_member(ProjectId, current.user_id)
        if not is_member and current.role != "Admin":
            raise HTTPException(status_code=403, detail="Not authorized for this project")
    elif current.role != "Admin":
         raise HTTPException(status_code=403, detail="Project ID required for students")

    rows = await db.get_submissions(ProjectId)
    return [_row_to_sub(r) for r in rows]

@router.get("/{submission_id}", response_model=SubmissionOut)
async def get_submission(
    submission_id: int,
    current: CurrentUser = Depends(get_current_user)
):
    """Get details of a single submission."""
    row = await db.get_submission_by_id(submission_id)
    if not row:
        raise HTTPException(status_code=404, detail="Submission not found")

    is_member = await db.is_project_member(row["projectid"], current.user_id)
    if not is_member and current.role != "Admin":
        raise HTTPException(status_code=403, detail="Not authorized to view this submission")

    return _row_to_sub(row)

@router.put("/{submission_id}", response_model=SubmissionOut)
async def update_submission(
    submission_id: int,
    SubmissionUrl: Optional[str] = Form(None),
    Comments: Optional[str] = Form(None),
    file_upload: Optional[UploadFile] = File(None),
    current: CurrentUser = Depends(get_current_user)
):
    """Update a submission (e.g. re-upload a file or change the URL). Only the owner can update."""
    row = await db.get_submission_by_id(submission_id)
    if not row:
        raise HTTPException(status_code=404, detail="Submission not found")

    if row["studentid"] != current.user_id:
        raise HTTPException(status_code=403, detail="Only the owner can update this submission")

    file_url = None
    if file_upload and file_upload.filename:
        filename = f"p{row['projectid']}_u{current.user_id}_{file_upload.filename}"
        filepath = os.path.join(settings.UPLOAD_DIR, filename)
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(file_upload.file, buffer)
        file_url = filename

    updated = await db.update_submission(submission_id, file_url, SubmissionUrl, Comments)
    return _row_to_sub(updated)

@router.patch("/{submission_id}/Feedback", response_model=SubmissionOut)
async def add_feedback(
    submission_id: int,
    payload: FeedbackUpdate,
    current: CurrentUser = Depends(require_roles("Lecturer", "Admin")),
):
    """Lecturer adds (or clears) feedback on a submission. Lecturer must
    supervise either the project that owns the submission, or the student
    who made it."""
    row = await db.get_submission_by_id(submission_id)
    if not row:
        raise HTTPException(status_code=404, detail="Submission not found")

    if current.role != "Admin":
        project = await db.get_project_by_id(row["projectid"])
        student = await db.get_user_by_id(row["studentid"])
        supervises_project = project and project.get("supervisorid") == current.user_id
        supervises_student = student and student.get("supervisorid") == current.user_id
        if not (supervises_project or supervises_student):
            raise HTTPException(status_code=403, detail="Not authorised to leave feedback on this submission")

    clear_feedback = payload.LecturerFeedback == ""
    feedback_value = None if clear_feedback else payload.LecturerFeedback
    clear_score = payload.Score == -1
    score_value = None if clear_score else payload.Score
    if score_value is not None and not (0 <= score_value <= 100):
        raise HTTPException(status_code=400, detail="Score must be between 0 and 100, or -1 to clear")

    updated = await db.update_submission_feedback(
        submission_id,
        feedback=feedback_value,
        score=score_value,
        clear_feedback=clear_feedback,
        clear_score=clear_score,
    )
    return _row_to_sub(updated)


@router.delete("/{submission_id}", status_code=204)
async def delete_submission(
    submission_id: int,
    current: CurrentUser = Depends(get_current_user)
):
    """Delete a submission and its associated file."""
    row = await db.get_submission_by_id(submission_id)
    if not row:
        raise HTTPException(status_code=404, detail="Submission not found")

    if current.role != "Admin" and row["studentid"] != current.user_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this submission")

    if row.get("fileurl"):
        filepath = os.path.join(settings.UPLOAD_DIR, row["fileurl"])
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
            except:
                pass

    await db.delete_submission(submission_id)
    return None
