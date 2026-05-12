"""
Thin wrappers around T-SQL stored procedures.

Rules:
  * No raw INSERT / UPDATE / DELETE here.
  * Every function calls EXEC sp_<Name> with parameterized values.
  * Each procedure ends with a SELECT, so we always fetch one row to get
    output values like new IDs.
"""
from typing import Optional
from src.db.session import get_pool, row_to_dict, rows_to_dicts


# ---------- helpers ----------
async def _exec_fetchone(sql: str, params: tuple) -> Optional[dict]:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, params)
            row = await cur.fetchone()
            return row_to_dict(cur, row)


async def _exec_fetchall(sql: str, params: tuple) -> list[dict]:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, params)
            rows = await cur.fetchall()
            return rows_to_dicts(cur, rows)


async def _exec_no_result(sql: str, params: tuple) -> None:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, params)


async def _exec_multi(sql: str, params: tuple) -> list[list[dict]]:
    """Run a procedure that returns multiple result sets. Returns a list of
    result sets, each a list of dict rows."""
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, params)
            results: list[list[dict]] = []
            while True:
                if cur.description:
                    rows = await cur.fetchall()
                    results.append(rows_to_dicts(cur, rows))
                if not await cur.nextset():
                    break
            return results


# ---------- USERS ----------
async def register_user(full_name: str, email: str, password_hash: str, user_role: str, index_number: Optional[str] = None) -> int:
    row = await _exec_fetchone(
        "EXEC sp_RegisterUser @FullName=?, @Email=?, @PasswordHash=?, @UserRole=?, @IndexNumber=?",
        (full_name, email, password_hash, user_role, index_number),
    )
    return row["userid"]


async def get_user_by_email(email: str) -> Optional[dict]:
    return await _exec_fetchone("EXEC sp_GetUserByEmail @Email=?", (email,))


async def get_user_by_email_or_index(identifier: str) -> Optional[dict]:
    """Lookup by Email OR IndexNumber. Used by login so students can sign in
    with either credential."""
    return await _exec_fetchone(
        "EXEC sp_GetUserByEmailOrIndex @Identifier=?", (identifier,),
    )


async def get_user_by_id(user_id: int) -> Optional[dict]:
    return await _exec_fetchone("EXEC sp_GetUserById @UserId=?", (user_id,))


async def get_all_users() -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetAllUsers", ())


async def update_user(
    user_id: int,
    full_name: Optional[str] = None,
    email: Optional[str] = None,
    user_role: Optional[str] = None,
    index_number: Optional[str] = None,
    password_hash: Optional[str] = None,
    clear_index: bool = False,
) -> Optional[dict]:
    """Partial update. Pass None for any field to leave it unchanged.
    Pass clear_index=True to explicitly NULL out IndexNumber."""
    return await _exec_fetchone(
        "EXEC sp_UpdateUser @UserId=?, @FullName=?, @Email=?, @UserRole=?, @IndexNumber=?, @PasswordHash=?, @ClearIndex=?",
        (user_id, full_name, email, user_role, index_number, password_hash, 1 if clear_index else 0),
    )


async def delete_user(user_id: int) -> None:
    await _exec_no_result("EXEC sp_DeleteUser @UserId=?", (user_id,))


# ---------- PROJECTS ----------
async def submit_proposal(title: str, description: str, supervisor_id: int, student_id: int, github_url: Optional[str] = None) -> int:
    row = await _exec_fetchone(
        "EXEC sp_SubmitProposal @ProjectTitle=?, @Description=?, @SupervisorId=?, @StudentId=?, @GithubUrl=?",
        (title, description, supervisor_id, student_id, github_url),
    )
    return row["projectid"]


async def get_projects(status: Optional[str] = None) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetProjects @Status=?", (status,))


async def get_project_by_id(project_id: int) -> Optional[dict]:
    return await _exec_fetchone("EXEC sp_GetProjectById @ProjectId=?", (project_id,))


async def update_project_status(project_id: int, status: str) -> None:
    await _exec_no_result(
        "EXEC sp_UpdateProjectStatus @ProjectId=?, @Status=?", (project_id, status)
    )


async def delete_project(project_id: int) -> None:
    await _exec_no_result("EXEC sp_DeleteProject @ProjectId=?", (project_id,))


async def assign_project_member(project_id: int, student_id: int, is_lead: bool) -> None:
    await _exec_no_result(
        "EXEC sp_AssignProjectMember @ProjectId=?, @StudentId=?, @IsLead=?",
        (project_id, student_id, 1 if is_lead else 0),
    )


async def is_project_member(project_id: int, user_id: int) -> bool:
    row = await _exec_fetchone(
        "EXEC sp_IsProjectMember @ProjectId=?, @UserId=?", (project_id, user_id)
    )
    return bool(row and row["ismember"])


async def get_my_projects(user_id: int) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetMyProjects @UserId=?", (user_id,))


async def get_supervised_projects(supervisor_id: int) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetSupervisedProjects @SupervisorId=?", (supervisor_id,))


async def get_project_members(project_id: int) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetProjectMembers @ProjectId=?", (project_id,))


async def update_project_github(project_id: int, github_url: Optional[str]) -> Optional[dict]:
    return await _exec_fetchone(
        "EXEC sp_UpdateProjectGithub @ProjectId=?, @GithubUrl=?",
        (project_id, github_url),
    )


async def update_project_details(
    project_id: int,
    project_title: Optional[str] = None,
    description: Optional[str] = None,
    github_url: Optional[str] = None,
    clear_github: bool = False,
) -> Optional[dict]:
    return await _exec_fetchone(
        "EXEC sp_UpdateProjectDetails @ProjectId=?, @ProjectTitle=?, @Description=?, @GithubUrl=?, @ClearGithub=?",
        (project_id, project_title, description, github_url, 1 if clear_github else 0),
    )


async def update_project_score(
    project_id: int,
    score: Optional[int] = None,
    review: Optional[str] = None,
    clear_score: bool = False,
    clear_review: bool = False,
) -> Optional[dict]:
    return await _exec_fetchone(
        "EXEC sp_UpdateProjectScore @ProjectId=?, @LecturerScore=?, @LecturerReview=?, @ClearScore=?, @ClearReview=?",
        (project_id, score, review, 1 if clear_score else 0, 1 if clear_review else 0),
    )


# ---------- TASKS / MILESTONES ----------
async def create_task(project_id: Optional[int], assigned_to: Optional[int], title: str, description: str) -> int:
    row = await _exec_fetchone(
        "EXEC sp_CreateTask @ProjectId=?, @AssignedToUserId=?, @TaskTitle=?, @TaskDescription=?",
        (project_id, assigned_to, title, description),
    )
    return row["taskid"]


async def get_tasks_for_user(user_id: int) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetTasksForUser @UserId=?", (user_id,))


# ---------- MEETINGS ----------
async def create_meeting(
    lecturer_id: int,
    student_id: Optional[int],
    title: str,
    description: Optional[str],
    scheduled_at,
) -> Optional[dict]:
    return await _exec_fetchone(
        "EXEC sp_CreateMeeting @LecturerId=?, @StudentId=?, @Title=?, @Description=?, @ScheduledAt=?",
        (lecturer_id, student_id, title, description, scheduled_at),
    )


async def get_meetings_for_user(user_id: int, user_role: str) -> list[dict]:
    return await _exec_fetchall(
        "EXEC sp_GetMeetingsForUser @UserId=?, @UserRole=?",
        (user_id, user_role),
    )


# ---------- UNREAD / SEEN ----------
async def get_unread_counts(user_id: int) -> Optional[dict]:
    return await _exec_fetchone("EXEC sp_GetUnreadCounts @UserId=?", (user_id,))


async def mark_category_seen(user_id: int, category: str) -> None:
    await _exec_no_result(
        "EXEC sp_MarkCategorySeen @UserId=?, @Category=?",
        (user_id, category),
    )


async def update_task_status(
    task_id: int,
    status: str,
    description: Optional[str],
    sort_order: Optional[int] = None,
) -> None:
    """sort_order: None = leave unchanged, -1 = clear back to NULL, otherwise set."""
    await _exec_no_result(
        "EXEC sp_UpdateTaskStatus @TaskId=?, @TaskStatus=?, @TaskDescription=?, @SortOrder=?",
        (task_id, status, description, sort_order),
    )


async def get_task_by_id(task_id: int) -> Optional[dict]:
    return await _exec_fetchone("EXEC sp_GetTaskById @TaskId=?", (task_id,))


async def get_tasks_by_project(project_id: int) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetTasksByProject @ProjectId=?", (project_id,))


async def set_milestone(project_id: int, title: str, due_date) -> int:
    row = await _exec_fetchone(
        "EXEC sp_SetMilestone @ProjectId=?, @MilestoneTitle=?, @DueDate=?",
        (project_id, title, due_date),
    )
    return row["milestoneid"]


# ---------- MESSAGES ----------
async def send_message(
    sender_id: int,
    project_id: Optional[int],
    recipient_id: Optional[int],
    content: str,
    supervisor_group_id: Optional[int] = None,
) -> int:
    row = await _exec_fetchone(
        "EXEC sp_SendMessage @SenderId=?, @ProjectId=?, @RecipientId=?, @SupervisorGroupId=?, @Content=?",
        (sender_id, project_id, recipient_id, supervisor_group_id, content),
    )
    return row["messageid"]


async def get_supervisor_group_messages(lecturer_id: int, caller_id: int) -> list[dict]:
    return await _exec_fetchall(
        "EXEC sp_GetSupervisorGroupMessages @LecturerId=?, @CallerId=?",
        (lecturer_id, caller_id),
    )


async def get_chat_history(project_id: int) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetChatHistory @ProjectId=?", (project_id,))


async def get_direct_messages(user_a: int, user_b: int) -> list[dict]:
    return await _exec_fetchall(
        "EXEC sp_GetDirectMessages @UserA=?, @UserB=?", (user_a, user_b)
    )


async def get_messages() -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetMessages", ())


async def get_message_by_id(message_id: int) -> Optional[dict]:
    return await _exec_fetchone("EXEC sp_GetMessageById @MessageId=?", (message_id,))


async def update_message(message_id: int, content: str) -> Optional[dict]:
    return await _exec_fetchone(
        "EXEC sp_UpdateMessage @MessageId=?, @Content=?", (message_id, content)
    )


async def delete_message(message_id: int) -> None:
    await _exec_no_result("EXEC sp_DeleteMessage @MessageId=?", (message_id,))


# ---------- SUBMISSIONS ----------
async def create_submission(
    project_id: int, student_id: int, file_url: Optional[str] = None, submission_url: Optional[str] = None, comments: Optional[str] = None
) -> dict:
    row = await _exec_fetchone(
        "EXEC sp_CreateSubmission @ProjectId=?, @StudentId=?, @FileUrl=?, @SubmissionUrl=?, @Comments=?",
        (project_id, student_id, file_url, submission_url, comments),
    )
    return row  # contains submissionid + versionnumber


async def get_submissions(project_id: Optional[int] = None) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetSubmissions @ProjectId=?", (project_id,))


async def get_submission_by_id(submission_id: int) -> Optional[dict]:
    return await _exec_fetchone("EXEC sp_GetSubmissionById @SubmissionId=?", (submission_id,))


async def update_submission(
    submission_id: int, file_url: Optional[str] = None, submission_url: Optional[str] = None, comments: Optional[str] = None
) -> Optional[dict]:
    return await _exec_fetchone(
        "EXEC sp_UpdateSubmission @SubmissionId=?, @FileUrl=?, @SubmissionUrl=?, @Comments=?",
        (submission_id, file_url, submission_url, comments),
    )


async def update_submission_feedback(
    submission_id: int,
    feedback: Optional[str] = None,
    score: Optional[int] = None,
    clear_feedback: bool = False,
    clear_score: bool = False,
) -> Optional[dict]:
    return await _exec_fetchone(
        "EXEC sp_UpdateSubmissionFeedback @SubmissionId=?, @LecturerFeedback=?, @Score=?, @ClearFeedback=?, @ClearScore=?",
        (submission_id, feedback, score, 1 if clear_feedback else 0, 1 if clear_score else 0),
    )


async def delete_submission(submission_id: int) -> None:
    await _exec_no_result("EXEC sp_DeleteSubmission @SubmissionId=?", (submission_id,))


# ---------- LECTURER VIEW ----------
async def get_my_students(lecturer_id: int) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetMyStudents @LecturerId=?", (lecturer_id,))


async def get_student_detail_for_lecturer(lecturer_id: int, student_id: int) -> list[list[dict]]:
    """Returns 3 result sets: [student_basics, projects, submissions]."""
    return await _exec_multi(
        "EXEC sp_GetStudentDetailForLecturer @LecturerId=?, @StudentId=?",
        (lecturer_id, student_id),
    )


# ---------- GRADING RUBRICS ----------
async def create_rubric(criteria_name: str, max_points: int) -> int:
    row = await _exec_fetchone(
        "EXEC sp_CreateRubric @CriteriaName=?, @MaxPoints=?", (criteria_name, max_points)
    )
    return row["rubricid"]


async def get_rubrics() -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetRubrics", ())


async def get_rubric_by_id(rubric_id: int) -> Optional[dict]:
    return await _exec_fetchone("EXEC sp_GetRubricById @RubricId=?", (rubric_id,))


async def update_rubric(rubric_id: int, criteria_name: str, max_points: int) -> Optional[dict]:
    return await _exec_fetchone(
        "EXEC sp_UpdateRubric @RubricId=?, @CriteriaName=?, @MaxPoints=?",
        (rubric_id, criteria_name, max_points),
    )


async def delete_rubric(rubric_id: int) -> None:
    await _exec_no_result("EXEC sp_DeleteRubric @RubricId=?", (rubric_id,))


# ---------- EVALUATIONS ----------
async def upsert_evaluation(project_id: int, student_id: int, rubric_id: int, score: float, feedback: str) -> dict:
    row = await _exec_fetchone(
        "EXEC sp_UpsertEvaluation @ProjectId=?, @StudentId=?, @RubricId=?, @Score=?, @Feedback=?",
        (project_id, student_id, rubric_id, score, feedback),
    )
    return row


async def get_evaluations(project_id: Optional[int] = None, student_id: Optional[int] = None) -> list[dict]:
    return await _exec_fetchall(
        "EXEC sp_GetEvaluations @ProjectId=?, @StudentId=?", (project_id, student_id)
    )


async def get_evaluation_by_id(evaluation_id: int) -> Optional[dict]:
    return await _exec_fetchone("EXEC sp_GetEvaluationById @EvaluationId=?", (evaluation_id,))


async def delete_evaluation(evaluation_id: int) -> None:
    await _exec_no_result("EXEC sp_DeleteEvaluation @EvaluationId=?", (evaluation_id,))


# ---------- ADMIN ----------
async def get_system_stats() -> dict:
    row = await _exec_fetchone("EXEC sp_GetSystemStats", ())
    return row or {}


async def get_students_for_admin() -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetStudentsForAdmin", ())


async def get_lecturers_for_admin() -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetLecturersForAdmin", ())


async def get_lecturer_students(lecturer_id: int) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetLecturerStudents @LecturerId=?", (lecturer_id,))


async def get_lecturer_groups(lecturer_id: int) -> list[dict]:
    """One row per (project, member). Projects with no members produce one row
    with NULL member columns — caller is expected to skip those when assembling
    the per-project member list."""
    return await _exec_fetchall("EXEC sp_GetLecturerGroups @LecturerId=?", (lecturer_id,))


async def assign_supervisor(student_id: int, lecturer_id: Optional[int]) -> Optional[dict]:
    return await _exec_fetchone(
        "EXEC sp_AssignSupervisor @StudentId=?, @LecturerId=?",
        (student_id, lecturer_id),
    )


async def get_activity_feed(limit: int = 50) -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetActivityFeed @Limit=?", (limit,))


async def get_message_stats() -> list[dict]:
    return await _exec_fetchall("EXEC sp_GetMessageStats", ())
