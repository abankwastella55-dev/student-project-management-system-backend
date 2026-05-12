-- Stored Procedures (SQL Server / T-SQL)
-- All mutations live here. Python only EXECs these — no raw INSERT/UPDATE/DELETE in app code.

SET NOCOUNT ON;
GO

-- ============ USERS ============
CREATE OR ALTER PROCEDURE sp_RegisterUser
    @FullName     NVARCHAR(150),
    @Email        NVARCHAR(150),
    @PasswordHash NVARCHAR(255),
    @UserRole     NVARCHAR(20),
    @IndexNumber  NVARCHAR(50) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO Users (FullName, Email, PasswordHash, UserRole, IndexNumber)
    VALUES (@FullName, @Email, @PasswordHash, @UserRole, @IndexNumber);
    SELECT CAST(SCOPE_IDENTITY() AS INT) AS UserId;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetUserByEmail
    @Email NVARCHAR(150)
AS
BEGIN
    SET NOCOUNT ON;
    SELECT UserId, FullName, Email, PasswordHash, UserRole, IndexNumber
    FROM Users
    WHERE Email = @Email;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetUserById
    @UserId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT u.UserId, u.FullName, u.Email, u.UserRole, u.CreatedAt, u.IndexNumber,
           u.SupervisorId,
           sup.FullName AS SupervisorName
    FROM Users u
    LEFT JOIN Users sup ON sup.UserId = u.SupervisorId
    WHERE u.UserId = @UserId;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetAllUsers
AS
BEGIN
    SET NOCOUNT ON;
    SELECT UserId, FullName, Email, UserRole, CreatedAt, IndexNumber
    FROM Users
    ORDER BY CreatedAt DESC;
END;
GO

-- Partial update. Any field passed as NULL is left unchanged. Pass @ClearIndex=1
-- to explicitly clear IndexNumber. @PasswordHash is only updated if non-NULL.
CREATE OR ALTER PROCEDURE sp_UpdateUser
    @UserId       INT,
    @FullName     NVARCHAR(150) = NULL,
    @Email        NVARCHAR(150) = NULL,
    @UserRole     NVARCHAR(20)  = NULL,
    @IndexNumber  NVARCHAR(50)  = NULL,
    @PasswordHash NVARCHAR(255) = NULL,
    @ClearIndex   BIT           = 0
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE Users
    SET FullName     = COALESCE(@FullName, FullName),
        Email        = COALESCE(@Email, Email),
        UserRole     = COALESCE(@UserRole, UserRole),
        IndexNumber  = CASE WHEN @ClearIndex = 1 THEN NULL ELSE COALESCE(@IndexNumber, IndexNumber) END,
        PasswordHash = COALESCE(@PasswordHash, PasswordHash)
    WHERE UserId = @UserId;

    SELECT UserId, FullName, Email, UserRole, CreatedAt, IndexNumber
    FROM Users
    WHERE UserId = @UserId;
END;
GO

-- Login by email OR index number. The index number column is currently only
-- populated for students, but the SP accepts either for any user.
CREATE OR ALTER PROCEDURE sp_GetUserByEmailOrIndex
    @Identifier NVARCHAR(150)
AS
BEGIN
    SET NOCOUNT ON;
    SELECT TOP 1 UserId, FullName, Email, PasswordHash, UserRole, IndexNumber
    FROM Users
    WHERE Email = @Identifier OR IndexNumber = @Identifier;
END;
GO

CREATE OR ALTER PROCEDURE sp_DeleteUser
    @UserId INT
AS
BEGIN
    SET NOCOUNT ON;
    DELETE FROM Users WHERE UserId = @UserId;
END;
GO

-- ============ PROJECTS ============
CREATE OR ALTER PROCEDURE sp_SubmitProposal
    @ProjectTitle NVARCHAR(200),
    @Description  NVARCHAR(MAX),
    @SupervisorId INT,
    @StudentId    INT,
    @GithubUrl    NVARCHAR(500) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @NewId INT;

    INSERT INTO Projects (ProjectTitle, Description, SupervisorId, ProjectStatus, GithubUrl)
    VALUES (@ProjectTitle, @Description, @SupervisorId, 'Proposed', @GithubUrl);

    SET @NewId = SCOPE_IDENTITY();

    INSERT INTO ProjectMembers (ProjectId, StudentId, IsLead)
    VALUES (@NewId, @StudentId, 1);

    SELECT @NewId AS ProjectId;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetProjects
    @Status NVARCHAR(20) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SELECT ProjectId, ProjectTitle, Description, ProjectStatus, SupervisorId, GithubUrl, CreatedAt
    FROM Projects
    WHERE @Status IS NULL OR ProjectStatus = @Status
    ORDER BY CreatedAt DESC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetProjectById
    @ProjectId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT ProjectId, ProjectTitle, Description, ProjectStatus, SupervisorId, GithubUrl,
           LecturerScore, LecturerReview, ScoredAt, CreatedAt
    FROM Projects
    WHERE ProjectId = @ProjectId;
END;
GO

-- ============ AWARD A SCORE + REVIEW ON A PROJECT (lecturer's overall mark) ============
CREATE OR ALTER PROCEDURE sp_UpdateProjectScore
    @ProjectId      INT,
    @LecturerScore  INT = NULL,
    @LecturerReview NVARCHAR(MAX) = NULL,
    @ClearScore     BIT = 0,
    @ClearReview    BIT = 0
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE Projects
    SET LecturerScore  = CASE WHEN @ClearScore = 1 THEN NULL
                              WHEN @LecturerScore IS NULL THEN LecturerScore
                              ELSE @LecturerScore END,
        LecturerReview = CASE WHEN @ClearReview = 1 THEN NULL
                              WHEN @LecturerReview IS NULL THEN LecturerReview
                              ELSE @LecturerReview END,
        ScoredAt       = SYSUTCDATETIME()
    WHERE ProjectId = @ProjectId;

    SELECT ProjectId, ProjectTitle, Description, ProjectStatus, SupervisorId, GithubUrl,
           LecturerScore, LecturerReview, ScoredAt, CreatedAt
    FROM Projects WHERE ProjectId = @ProjectId;
END;
GO

CREATE OR ALTER PROCEDURE sp_UpdateProjectStatus
    @ProjectId INT,
    @Status    NVARCHAR(20)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE Projects SET ProjectStatus = @Status WHERE ProjectId = @ProjectId;
END;
GO

CREATE OR ALTER PROCEDURE sp_DeleteProject
    @ProjectId INT
AS
BEGIN
    SET NOCOUNT ON;
    DELETE FROM Projects WHERE ProjectId = @ProjectId;
END;
GO

CREATE OR ALTER PROCEDURE sp_AssignProjectMember
    @ProjectId INT,
    @StudentId INT,
    @IsLead    BIT
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (
        SELECT 1 FROM ProjectMembers
        WHERE ProjectId = @ProjectId AND StudentId = @StudentId
    )
    BEGIN
        INSERT INTO ProjectMembers (ProjectId, StudentId, IsLead)
        VALUES (@ProjectId, @StudentId, @IsLead);
    END
END;
GO

CREATE OR ALTER PROCEDURE sp_IsProjectMember
    @ProjectId INT,
    @UserId    INT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @IsMember BIT = 0;

    IF EXISTS (SELECT 1 FROM ProjectMembers WHERE ProjectId = @ProjectId AND StudentId = @UserId)
        SET @IsMember = 1;
    ELSE IF EXISTS (SELECT 1 FROM Projects WHERE ProjectId = @ProjectId AND SupervisorId = @UserId)
        SET @IsMember = 1;

    SELECT @IsMember AS IsMember;
END;
GO

-- ============ TASKS / MILESTONES ============
CREATE OR ALTER PROCEDURE sp_CreateTask
    @ProjectId        INT = NULL,
    @AssignedToUserId INT = NULL,
    @TaskTitle        NVARCHAR(200),
    @TaskDescription  NVARCHAR(MAX) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO Tasks (ProjectId, AssignedToUserId, TaskTitle, TaskDescription)
    VALUES (@ProjectId, @AssignedToUserId, @TaskTitle, @TaskDescription);
    SELECT CAST(SCOPE_IDENTITY() AS INT) AS TaskId;
END;
GO

-- Tasks visible to a user: tasks they're directly assigned, plus tasks on
-- projects they belong to (so a lecturer sees what they assigned and a
-- student sees both project tasks and direct assignments).
CREATE OR ALTER PROCEDURE sp_GetTasksForUser
    @UserId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT TaskId, ProjectId, AssignedToUserId, TaskTitle, TaskDescription,
           TaskStatus, SortOrder, CreatedAt, ProjectTitle
    FROM (
        SELECT DISTINCT t.TaskId, t.ProjectId, t.AssignedToUserId,
               t.TaskTitle, t.TaskDescription, t.TaskStatus, t.SortOrder, t.CreatedAt,
               p.ProjectTitle
        FROM Tasks t
        LEFT JOIN Projects p ON p.ProjectId = t.ProjectId
        LEFT JOIN ProjectMembers pm ON pm.ProjectId = t.ProjectId AND pm.StudentId = @UserId
        WHERE t.AssignedToUserId = @UserId
           OR pm.StudentId = @UserId
           OR (t.ProjectId IS NOT NULL AND p.SupervisorId = @UserId)
    ) x
    ORDER BY TaskStatus, COALESCE(SortOrder, 2147483647), CreatedAt DESC;
END;
GO

-- @SortOrder NULL means "leave as is". Pass an explicit number to set; pass -1
-- as a sentinel to clear it back to NULL (lets a re-shuffle reset positions).
CREATE OR ALTER PROCEDURE sp_UpdateTaskStatus
    @TaskId          INT,
    @TaskStatus      NVARCHAR(20),
    @TaskDescription NVARCHAR(MAX) = NULL,
    @SortOrder       INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE Tasks
    SET TaskStatus      = @TaskStatus,
        TaskDescription = COALESCE(@TaskDescription, TaskDescription),
        SortOrder       = CASE WHEN @SortOrder = -1 THEN NULL
                               WHEN @SortOrder IS NULL THEN SortOrder
                               ELSE @SortOrder END
    WHERE TaskId = @TaskId;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetTasksByProject
    @ProjectId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT TaskId, ProjectId, AssignedToUserId, TaskTitle, TaskDescription,
           TaskStatus, SortOrder, CreatedAt
    FROM Tasks
    WHERE ProjectId = @ProjectId
    ORDER BY TaskStatus, COALESCE(SortOrder, 2147483647), CreatedAt DESC;
END;
GO

CREATE OR ALTER PROCEDURE sp_SetMilestone
    @ProjectId      INT,
    @MilestoneTitle NVARCHAR(200),
    @DueDate        DATE
AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO Milestones (ProjectId, MilestoneTitle, DueDate)
    VALUES (@ProjectId, @MilestoneTitle, @DueDate);
    SELECT CAST(SCOPE_IDENTITY() AS INT) AS MilestoneId;
END;
GO

-- ============ MEETINGS ============
CREATE OR ALTER PROCEDURE sp_CreateMeeting
    @LecturerId  INT,
    @StudentId   INT = NULL,         -- NULL = whole cohort
    @Title       NVARCHAR(200),
    @Description NVARCHAR(MAX) = NULL,
    @ScheduledAt DATETIME2
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (SELECT 1 FROM Users WHERE UserId = @LecturerId AND UserRole = 'Lecturer')
        THROW 50401, 'LecturerId is not a Lecturer', 1;

    -- 1-on-1 meetings only with the lecturer's own assigned students.
    IF @StudentId IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM Users
           WHERE UserId = @StudentId AND UserRole = 'Student' AND SupervisorId = @LecturerId
       )
        THROW 50402, 'Student is not assigned to this lecturer', 1;

    INSERT INTO Meetings (LecturerId, StudentId, Title, Description, ScheduledAt)
    VALUES (@LecturerId, @StudentId, @Title, @Description, @ScheduledAt);

    DECLARE @NewId INT = SCOPE_IDENTITY();

    SELECT m.MeetingId, m.LecturerId, m.StudentId, m.Title, m.Description,
           m.ScheduledAt, m.CreatedAt,
           lec.FullName AS LecturerName,
           stu.FullName AS StudentName
    FROM Meetings m
    LEFT JOIN Users lec ON lec.UserId = m.LecturerId
    LEFT JOIN Users stu ON stu.UserId = m.StudentId
    WHERE m.MeetingId = @NewId;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetMeetingsForUser
    @UserId   INT,
    @UserRole NVARCHAR(20)
AS
BEGIN
    SET NOCOUNT ON;
    SELECT m.MeetingId, m.LecturerId, m.StudentId, m.Title, m.Description,
           m.ScheduledAt, m.CreatedAt,
           lec.FullName AS LecturerName,
           stu.FullName AS StudentName
    FROM Meetings m
    LEFT JOIN Users lec ON lec.UserId = m.LecturerId
    LEFT JOIN Users stu ON stu.UserId = m.StudentId
    WHERE
        -- Lecturer sees every meeting they scheduled.
        (m.LecturerId = @UserId AND @UserRole = 'Lecturer')
        OR
        -- Student sees: their 1-on-1s, plus cohort meetings from their supervisor.
        (
            @UserRole = 'Student'
            AND (
                m.StudentId = @UserId
                OR (
                    m.StudentId IS NULL
                    AND m.LecturerId = (SELECT SupervisorId FROM Users WHERE UserId = @UserId)
                )
            )
        )
        OR @UserRole = 'Admin'
    ORDER BY m.ScheduledAt ASC;
END;
GO

-- ============ MESSAGES ============
CREATE OR ALTER PROCEDURE sp_SendMessage
    @SenderId           INT,
    @ProjectId          INT = NULL,
    @RecipientId        INT = NULL,
    @SupervisorGroupId  INT = NULL,
    @Content            NVARCHAR(MAX)
AS
BEGIN
    SET NOCOUNT ON;
    IF @ProjectId IS NULL AND @RecipientId IS NULL AND @SupervisorGroupId IS NULL
    BEGIN
        THROW 50001, 'A message must target ProjectId, RecipientId, or SupervisorGroupId', 1;
    END

    -- Authorisation for supervisor-group sends: only the lecturer or one of
    -- their assigned students can post.
    IF @SupervisorGroupId IS NOT NULL
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM Users WHERE UserId = @SupervisorGroupId AND UserRole = 'Lecturer')
            THROW 50301, 'SupervisorGroupId does not refer to a Lecturer', 1;
        IF @SenderId <> @SupervisorGroupId
           AND NOT EXISTS (SELECT 1 FROM Users WHERE UserId = @SenderId AND SupervisorId = @SupervisorGroupId)
            THROW 50302, 'Sender is not part of this supervisor group', 1;
    END

    INSERT INTO Messages (SenderId, ProjectId, RecipientId, SupervisorGroupId, Content)
    VALUES (@SenderId, @ProjectId, @RecipientId, @SupervisorGroupId, @Content);

    DECLARE @NewId INT = SCOPE_IDENTITY();

    IF @RecipientId IS NOT NULL
    BEGIN
        INSERT INTO Notifications (UserId, NotificationType, Message)
        VALUES (@RecipientId, 'Message', N'You have a new message');
    END

    SELECT @NewId AS MessageId;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetChatHistory
    @ProjectId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT MessageId, SenderId, ProjectId, RecipientId, SupervisorGroupId, Content, CreatedAt
    FROM Messages
    WHERE ProjectId = @ProjectId
    ORDER BY CreatedAt ASC;
END;
GO

-- Read history of a lecturer's cohort chat. Caller must be the lecturer
-- themselves OR a student assigned to that lecturer.
CREATE OR ALTER PROCEDURE sp_GetSupervisorGroupMessages
    @LecturerId INT,
    @CallerId   INT
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS (SELECT 1 FROM Users WHERE UserId = @LecturerId AND UserRole = 'Lecturer')
        THROW 50311, 'LecturerId does not refer to a Lecturer', 1;

    IF @CallerId <> @LecturerId
       AND NOT EXISTS (SELECT 1 FROM Users WHERE UserId = @CallerId AND SupervisorId = @LecturerId)
        THROW 50312, 'You are not a member of this supervisor group', 1;

    SELECT MessageId, SenderId, ProjectId, RecipientId, SupervisorGroupId, Content, CreatedAt
    FROM Messages
    WHERE SupervisorGroupId = @LecturerId
    ORDER BY CreatedAt ASC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetMessages
AS
BEGIN
    SET NOCOUNT ON;
    SELECT MessageId, SenderId, ProjectId, RecipientId, SupervisorGroupId, Content, CreatedAt
    FROM Messages
    ORDER BY CreatedAt DESC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetMessageById
    @MessageId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT MessageId, SenderId, ProjectId, RecipientId, SupervisorGroupId, Content, CreatedAt
    FROM Messages
    WHERE MessageId = @MessageId;
END;
GO

CREATE OR ALTER PROCEDURE sp_UpdateMessage
    @MessageId INT,
    @Content   NVARCHAR(MAX)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE Messages
    SET Content = @Content,
        UpdatedAt = SYSUTCDATETIME()
    WHERE MessageId = @MessageId;

    SELECT MessageId, SenderId, ProjectId, RecipientId, SupervisorGroupId, Content, CreatedAt
    FROM Messages
    WHERE MessageId = @MessageId;
END;
GO

CREATE OR ALTER PROCEDURE sp_DeleteMessage
    @MessageId INT
AS
BEGIN
    SET NOCOUNT ON;
    DELETE FROM Messages WHERE MessageId = @MessageId;
END;
GO

-- ============ SUBMISSIONS ============
CREATE OR ALTER PROCEDURE sp_CreateSubmission
    @ProjectId     INT,
    @StudentId     INT,
    @FileUrl       NVARCHAR(500) = NULL,
    @SubmissionUrl NVARCHAR(500) = NULL,
    @Comments      NVARCHAR(MAX) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @NextVersion INT;

    SELECT @NextVersion = ISNULL(MAX(VersionNumber), 0) + 1
    FROM Submissions
    WHERE ProjectId = @ProjectId;

    INSERT INTO Submissions (ProjectId, StudentId, FileUrl, VersionNumber, SubmissionUrl, Comments)
    VALUES (@ProjectId, @StudentId, @FileUrl, @NextVersion, @SubmissionUrl, @Comments);

    SELECT CAST(SCOPE_IDENTITY() AS INT) AS SubmissionId,
           @NextVersion              AS VersionNumber;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetSubmissions
    @ProjectId INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SELECT SubmissionId, ProjectId, StudentId, FileUrl, VersionNumber, CreatedAt,
           SubmissionUrl, Comments, LecturerFeedback, FeedbackAt, Score
    FROM Submissions
    WHERE @ProjectId IS NULL OR ProjectId = @ProjectId
    ORDER BY CreatedAt DESC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetSubmissionById
    @SubmissionId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT SubmissionId, ProjectId, StudentId, FileUrl, VersionNumber, CreatedAt,
           SubmissionUrl, Comments, LecturerFeedback, FeedbackAt, Score
    FROM Submissions
    WHERE SubmissionId = @SubmissionId;
END;
GO

CREATE OR ALTER PROCEDURE sp_UpdateSubmission
    @SubmissionId  INT,
    @FileUrl       NVARCHAR(500) = NULL,
    @SubmissionUrl NVARCHAR(500) = NULL,
    @Comments      NVARCHAR(MAX) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE Submissions
    SET FileUrl       = COALESCE(@FileUrl, FileUrl),
        SubmissionUrl = COALESCE(@SubmissionUrl, SubmissionUrl),
        Comments      = COALESCE(@Comments, Comments),
        UpdatedAt     = SYSUTCDATETIME()
    WHERE SubmissionId = @SubmissionId;

    SELECT SubmissionId, ProjectId, StudentId, FileUrl, VersionNumber, CreatedAt,
           SubmissionUrl, Comments, LecturerFeedback, FeedbackAt, Score
    FROM Submissions
    WHERE SubmissionId = @SubmissionId;
END;
GO

CREATE OR ALTER PROCEDURE sp_UpdateSubmissionFeedback
    @SubmissionId      INT,
    @LecturerFeedback  NVARCHAR(MAX) = NULL,
    @Score             INT           = NULL,
    @ClearFeedback     BIT           = 0,
    @ClearScore        BIT           = 0
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE Submissions
    SET LecturerFeedback = CASE WHEN @ClearFeedback = 1 THEN NULL
                                WHEN @LecturerFeedback IS NULL THEN LecturerFeedback
                                ELSE @LecturerFeedback END,
        Score            = CASE WHEN @ClearScore = 1 THEN NULL
                                WHEN @Score IS NULL THEN Score
                                ELSE @Score END,
        FeedbackAt       = SYSUTCDATETIME(),
        UpdatedAt        = SYSUTCDATETIME()
    WHERE SubmissionId = @SubmissionId;

    SELECT SubmissionId, ProjectId, StudentId, FileUrl, VersionNumber, CreatedAt,
           SubmissionUrl, Comments, LecturerFeedback, FeedbackAt, Score
    FROM Submissions
    WHERE SubmissionId = @SubmissionId;
END;
GO

-- ============ LECTURER VIEW ============
CREATE OR ALTER PROCEDURE sp_GetMyStudents
    @LecturerId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        s.UserId, s.FullName, s.Email, s.IndexNumber, s.CreatedAt,
        (SELECT COUNT(*) FROM ProjectMembers pm WHERE pm.StudentId = s.UserId) AS ProjectCount,
        (SELECT COUNT(*) FROM Submissions sub WHERE sub.StudentId = s.UserId) AS SubmissionCount,
        (SELECT TOP 1 p.GithubUrl
         FROM ProjectMembers pm
         JOIN Projects p ON p.ProjectId = pm.ProjectId
         WHERE pm.StudentId = s.UserId AND p.GithubUrl IS NOT NULL
         ORDER BY p.UpdatedAt DESC) AS LatestGithubUrl
    FROM Users s
    WHERE s.UserRole = 'Student' AND s.SupervisorId = @LecturerId
    ORDER BY s.FullName ASC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetStudentDetailForLecturer
    @LecturerId INT,
    @StudentId  INT
AS
BEGIN
    SET NOCOUNT ON;

    -- Authorization: the requesting lecturer must be assigned as the student's supervisor.
    IF NOT EXISTS (
        SELECT 1 FROM Users
        WHERE UserId = @StudentId AND UserRole = 'Student' AND SupervisorId = @LecturerId
    )
        THROW 50201, 'Student is not assigned to you', 1;

    -- Result set 1: student basics
    SELECT UserId, FullName, Email, IndexNumber, CreatedAt
    FROM Users
    WHERE UserId = @StudentId;

    -- Result set 2: student's projects
    SELECT * FROM (
        SELECT DISTINCT p.ProjectId, p.ProjectTitle, p.Description, p.ProjectStatus,
               p.SupervisorId, p.GithubUrl, p.LecturerScore, p.LecturerReview, p.ScoredAt,
               p.CreatedAt,
               sup.FullName AS SupervisorName,
               (SELECT ISNULL(SUM(s.Score), 0) FROM Submissions s
                WHERE s.ProjectId = p.ProjectId AND s.Score IS NOT NULL) AS SubmissionScoreSum,
               (SELECT COUNT(*) FROM Submissions s
                WHERE s.ProjectId = p.ProjectId AND s.Score IS NOT NULL) AS ScoredSubmissionCount
        FROM Projects p
        LEFT JOIN Users sup ON sup.UserId = p.SupervisorId
        INNER JOIN ProjectMembers pm ON pm.ProjectId = p.ProjectId
        WHERE pm.StudentId = @StudentId
    ) x
    ORDER BY CreatedAt DESC;

    -- Result set 3: student's submissions across all their projects
    SELECT s.SubmissionId, s.ProjectId, s.StudentId, s.FileUrl, s.SubmissionUrl,
           s.Comments, s.LecturerFeedback, s.FeedbackAt, s.Score,
           s.VersionNumber, s.CreatedAt,
           p.ProjectTitle
    FROM Submissions s
    JOIN Projects p ON p.ProjectId = s.ProjectId
    WHERE s.StudentId = @StudentId
    ORDER BY s.CreatedAt DESC;
END;
GO

CREATE OR ALTER PROCEDURE sp_DeleteSubmission
    @SubmissionId INT
AS
BEGIN
    SET NOCOUNT ON;
    DELETE FROM Submissions WHERE SubmissionId = @SubmissionId;
END;
GO

-- ============ GRADING RUBRICS ============
CREATE OR ALTER PROCEDURE sp_CreateRubric
    @CriteriaName NVARCHAR(150),
    @MaxPoints    INT
AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO GradingRubrics (CriteriaName, MaxPoints)
    VALUES (@CriteriaName, @MaxPoints);
    SELECT CAST(SCOPE_IDENTITY() AS INT) AS RubricId;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetRubrics
AS
BEGIN
    SET NOCOUNT ON;
    SELECT RubricId, CriteriaName, MaxPoints, CreatedAt
    FROM GradingRubrics
    ORDER BY CriteriaName ASC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetRubricById
    @RubricId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT RubricId, CriteriaName, MaxPoints, CreatedAt
    FROM GradingRubrics
    WHERE RubricId = @RubricId;
END;
GO

CREATE OR ALTER PROCEDURE sp_UpdateRubric
    @RubricId     INT,
    @CriteriaName NVARCHAR(150),
    @MaxPoints    INT
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE GradingRubrics
    SET CriteriaName = @CriteriaName,
        MaxPoints    = @MaxPoints,
        UpdatedAt    = SYSUTCDATETIME()
    WHERE RubricId = @RubricId;
    
    SELECT RubricId, CriteriaName, MaxPoints, CreatedAt
    FROM GradingRubrics
    WHERE RubricId = @RubricId;
END;
GO

CREATE OR ALTER PROCEDURE sp_DeleteRubric
    @RubricId INT
AS
BEGIN
    SET NOCOUNT ON;
    DELETE FROM GradingRubrics WHERE RubricId = @RubricId;
END;
GO

-- ============ EVALUATIONS ============
CREATE OR ALTER PROCEDURE sp_UpsertEvaluation
    @ProjectId INT,
    @StudentId INT,
    @RubricId  INT,
    @Score     DECIMAL(5,2),
    @Feedback  NVARCHAR(MAX) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @EvalId INT;

    SELECT @EvalId = EvaluationId
    FROM Evaluations
    WHERE ProjectId = @ProjectId AND StudentId = @StudentId AND RubricId = @RubricId;

    IF @EvalId IS NULL
    BEGIN
        INSERT INTO Evaluations (ProjectId, StudentId, RubricId, Score, Feedback)
        VALUES (@ProjectId, @StudentId, @RubricId, @Score, @Feedback);
        SET @EvalId = SCOPE_IDENTITY();
    END
    ELSE
    BEGIN
        UPDATE Evaluations
        SET Score    = @Score,
            Feedback = @Feedback,
            UpdatedAt = SYSUTCDATETIME()
        WHERE EvaluationId = @EvalId;
    END

    SELECT EvaluationId, ProjectId, StudentId, RubricId, Score, Feedback, CreatedAt
    FROM Evaluations
    WHERE EvaluationId = @EvalId;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetEvaluations
    @ProjectId INT = NULL,
    @StudentId INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SELECT e.EvaluationId, e.ProjectId, e.StudentId, e.RubricId, e.Score, e.Feedback, e.CreatedAt,
           r.CriteriaName, r.MaxPoints
    FROM Evaluations e
    JOIN GradingRubrics r ON e.RubricId = r.RubricId
    WHERE (@ProjectId IS NULL OR e.ProjectId = @ProjectId)
      AND (@StudentId IS NULL OR e.StudentId = @StudentId)
    ORDER BY e.CreatedAt DESC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetEvaluationById
    @EvaluationId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT EvaluationId, ProjectId, StudentId, RubricId, Score, Feedback, CreatedAt
    FROM Evaluations
    WHERE EvaluationId = @EvaluationId;
END;
GO

CREATE OR ALTER PROCEDURE sp_DeleteEvaluation
    @EvaluationId INT
AS
BEGIN
    SET NOCOUNT ON;
    DELETE FROM Evaluations WHERE EvaluationId = @EvaluationId;
END;
GO

-- ============ DASHBOARD HELPERS ============
CREATE OR ALTER PROCEDURE sp_GetMyProjects
    @UserId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT * FROM (
        SELECT DISTINCT p.ProjectId, p.ProjectTitle, p.Description, p.ProjectStatus,
               p.SupervisorId, p.GithubUrl, p.LecturerScore, p.LecturerReview, p.ScoredAt,
               p.CreatedAt,
               sup.FullName AS SupervisorName, sup.Email AS SupervisorEmail,
               (SELECT ISNULL(SUM(s.Score), 0) FROM Submissions s
                WHERE s.ProjectId = p.ProjectId AND s.Score IS NOT NULL) AS SubmissionScoreSum,
               (SELECT COUNT(*) FROM Submissions s
                WHERE s.ProjectId = p.ProjectId AND s.Score IS NOT NULL) AS ScoredSubmissionCount
        FROM Projects p
        LEFT JOIN Users sup ON sup.UserId = p.SupervisorId
        INNER JOIN ProjectMembers pm ON pm.ProjectId = p.ProjectId
        WHERE pm.StudentId = @UserId
    ) x
    ORDER BY CreatedAt DESC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetSupervisedProjects
    @SupervisorId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT p.ProjectId, p.ProjectTitle, p.Description, p.ProjectStatus,
           p.SupervisorId, p.GithubUrl, p.LecturerScore, p.LecturerReview, p.ScoredAt,
           p.CreatedAt,
           sup.FullName AS SupervisorName, sup.Email AS SupervisorEmail,
           (SELECT ISNULL(SUM(s.Score), 0) FROM Submissions s
            WHERE s.ProjectId = p.ProjectId AND s.Score IS NOT NULL) AS SubmissionScoreSum,
           (SELECT COUNT(*) FROM Submissions s
            WHERE s.ProjectId = p.ProjectId AND s.Score IS NOT NULL) AS ScoredSubmissionCount
    FROM Projects p
    LEFT JOIN Users sup ON sup.UserId = p.SupervisorId
    WHERE p.SupervisorId = @SupervisorId
    ORDER BY p.CreatedAt DESC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetProjectMembers
    @ProjectId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT pm.MembershipId, pm.ProjectId, pm.StudentId, pm.IsLead,
           u.FullName, u.Email, u.IndexNumber
    FROM ProjectMembers pm
    INNER JOIN Users u ON u.UserId = pm.StudentId
    WHERE pm.ProjectId = @ProjectId
    ORDER BY pm.IsLead DESC, u.FullName ASC;
END;
GO

CREATE OR ALTER PROCEDURE sp_UpdateProjectGithub
    @ProjectId INT,
    @GithubUrl NVARCHAR(500)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE Projects SET GithubUrl = @GithubUrl WHERE ProjectId = @ProjectId;
    SELECT ProjectId, ProjectTitle, Description, ProjectStatus, SupervisorId, GithubUrl,
           LecturerScore, LecturerReview, ScoredAt, CreatedAt
    FROM Projects WHERE ProjectId = @ProjectId;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetDirectMessages
    @UserA INT,
    @UserB INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT MessageId, SenderId, ProjectId, RecipientId, SupervisorGroupId, Content, CreatedAt
    FROM Messages
    WHERE ProjectId IS NULL
      AND SupervisorGroupId IS NULL
      AND ((SenderId = @UserA AND RecipientId = @UserB)
        OR (SenderId = @UserB AND RecipientId = @UserA))
    ORDER BY CreatedAt ASC;
END;
GO

-- ============ ADMIN ============
CREATE OR ALTER PROCEDURE sp_GetSystemStats
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        (SELECT COUNT(*) FROM Users WHERE UserRole = 'Student')  AS StudentCount,
        (SELECT COUNT(*) FROM Users WHERE UserRole = 'Lecturer') AS LecturerCount,
        (SELECT COUNT(*) FROM Users WHERE UserRole = 'Admin')    AS AdminCount,
        (SELECT COUNT(*) FROM Projects)                          AS ProjectCount,
        (SELECT COUNT(*) FROM Projects WHERE ProjectStatus = 'Active')   AS ActiveProjectCount,
        (SELECT COUNT(*) FROM Projects WHERE ProjectStatus = 'Proposed') AS PendingProposalCount,
        (SELECT COUNT(*) FROM Submissions)                       AS FileCount,
        (SELECT COUNT(*) FROM Users WHERE UserRole = 'Student' AND SupervisorId IS NULL) AS UnassignedStudentCount;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetStudentsForAdmin
AS
BEGIN
    SET NOCOUNT ON;
    SELECT s.UserId, s.FullName, s.Email, s.IndexNumber, s.CreatedAt,
           s.SupervisorId,
           sup.FullName AS SupervisorName,
           sup.Email    AS SupervisorEmail
    FROM Users s
    LEFT JOIN Users sup ON sup.UserId = s.SupervisorId
    WHERE s.UserRole = 'Student'
    ORDER BY s.FullName ASC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetLecturersForAdmin
AS
BEGIN
    SET NOCOUNT ON;
    SELECT l.UserId, l.FullName, l.Email, l.CreatedAt,
           (SELECT COUNT(*) FROM Users s WHERE s.UserRole = 'Student' AND s.SupervisorId = l.UserId) AS StudentCount,
           (SELECT COUNT(*) FROM Projects p WHERE p.SupervisorId = l.UserId) AS GroupCount
    FROM Users l
    WHERE l.UserRole = 'Lecturer'
    ORDER BY l.FullName ASC;
END;
GO

-- One row per (project, member). Projects with no members still appear (LEFT JOIN);
-- in that case all member columns are NULL and the Python wrapper drops them.
CREATE OR ALTER PROCEDURE sp_GetLecturerGroups
    @LecturerId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT p.ProjectId, p.ProjectTitle, p.Description, p.ProjectStatus, p.GithubUrl,
           p.LecturerScore, p.CreatedAt,
           pm.MembershipId, pm.IsLead,
           u.UserId AS StudentId, u.FullName AS MemberFullName,
           u.Email  AS MemberEmail, u.IndexNumber AS MemberIndexNumber
    FROM Projects p
    LEFT JOIN ProjectMembers pm ON pm.ProjectId = p.ProjectId
    LEFT JOIN Users u ON u.UserId = pm.StudentId
    WHERE p.SupervisorId = @LecturerId
    ORDER BY p.CreatedAt DESC, pm.IsLead DESC, u.FullName ASC;
END;
GO

CREATE OR ALTER PROCEDURE sp_GetLecturerStudents
    @LecturerId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT UserId, FullName, Email, IndexNumber, CreatedAt
    FROM Users
    WHERE UserRole = 'Student' AND SupervisorId = @LecturerId
    ORDER BY FullName ASC;
END;
GO

CREATE OR ALTER PROCEDURE sp_AssignSupervisor
    @StudentId  INT,
    @LecturerId INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (SELECT 1 FROM Users WHERE UserId = @StudentId AND UserRole = 'Student')
        THROW 50101, 'StudentId does not refer to a Student user', 1;
    IF @LecturerId IS NOT NULL AND
       NOT EXISTS (SELECT 1 FROM Users WHERE UserId = @LecturerId AND UserRole = 'Lecturer')
        THROW 50102, 'LecturerId does not refer to a Lecturer user', 1;

    UPDATE Users SET SupervisorId = @LecturerId WHERE UserId = @StudentId;

    SELECT s.UserId, s.FullName, s.Email, s.IndexNumber, s.CreatedAt,
           s.SupervisorId,
           sup.FullName AS SupervisorName, sup.Email AS SupervisorEmail
    FROM Users s
    LEFT JOIN Users sup ON sup.UserId = s.SupervisorId
    WHERE s.UserId = @StudentId;
END;
GO

-- Activity feed for admin: project events + file uploads + DM volume.
-- IMPORTANT: never returns Messages.Content. Only counts and metadata.
CREATE OR ALTER PROCEDURE sp_GetActivityFeed
    @Limit INT = 50
AS
BEGIN
    SET NOCOUNT ON;
    SELECT TOP (@Limit) Kind, ActorName, TargetName, Detail, ProjectTitle, CreatedAt
    FROM (
        SELECT 'project_created' AS Kind,
               sup.FullName       AS ActorName,
               p.ProjectTitle     AS TargetName,
               p.ProjectStatus    AS Detail,
               p.ProjectTitle,
               p.CreatedAt
        FROM Projects p
        LEFT JOIN Users sup ON sup.UserId = p.SupervisorId

        UNION ALL

        SELECT 'project_status' AS Kind,
               sup.FullName     AS ActorName,
               p.ProjectTitle   AS TargetName,
               p.ProjectStatus  AS Detail,
               p.ProjectTitle,
               p.UpdatedAt      AS CreatedAt
        FROM Projects p
        LEFT JOIN Users sup ON sup.UserId = p.SupervisorId
        WHERE p.UpdatedAt <> p.CreatedAt

        UNION ALL

        SELECT 'file_upload' AS Kind,
               u.FullName     AS ActorName,
               COALESCE(s.FileUrl, s.SubmissionUrl, N'(empty submission)') AS TargetName,
               CONCAT(N'v', s.VersionNumber) AS Detail,
               p.ProjectTitle,
               s.CreatedAt
        FROM Submissions s
        JOIN Users u    ON u.UserId    = s.StudentId
        JOIN Projects p ON p.ProjectId = s.ProjectId
    ) AS feed
    ORDER BY CreatedAt DESC;
END;
GO

-- Aggregate message volume per (student, lecturer) pair WITHOUT exposing content.
CREATE OR ALTER PROCEDURE sp_GetMessageStats
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        student.UserId    AS StudentId,
        student.FullName  AS StudentName,
        lecturer.UserId   AS LecturerId,
        lecturer.FullName AS LecturerName,
        COUNT(*)          AS MessageCount,
        MAX(m.CreatedAt)  AS LastMessageAt
    FROM Messages m
    JOIN Users sender    ON sender.UserId    = m.SenderId
    JOIN Users recipient ON recipient.UserId = m.RecipientId
    CROSS APPLY (
        SELECT
            CASE WHEN sender.UserRole = 'Student'  THEN sender.UserId ELSE recipient.UserId END AS StudentId,
            CASE WHEN sender.UserRole = 'Lecturer' THEN sender.UserId ELSE recipient.UserId END AS LecturerId
    ) pair
    JOIN Users student  ON student.UserId  = pair.StudentId  AND student.UserRole  = 'Student'
    JOIN Users lecturer ON lecturer.UserId = pair.LecturerId AND lecturer.UserRole = 'Lecturer'
    WHERE m.RecipientId IS NOT NULL
    GROUP BY student.UserId, student.FullName, lecturer.UserId, lecturer.FullName
    ORDER BY MAX(m.CreatedAt) DESC;
END;
GO

-- ============ UNREAD / SEEN ============
CREATE OR ALTER PROCEDURE sp_GetUnreadCounts
    @UserId INT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @LastMsg DATETIME2, @LastMeet DATETIME2, @LastTask DATETIME2;
    DECLARE @SupervisorId INT, @UserRole NVARCHAR(20);
    SELECT @LastMsg = LastSeenMessagesAt, @LastMeet = LastSeenMeetingsAt, @LastTask = LastSeenTasksAt,
           @SupervisorId = SupervisorId, @UserRole = UserRole
    FROM Users WHERE UserId = @UserId;

    DECLARE @ZeroDate DATETIME2 = '1900-01-01';
    SET @LastMsg  = ISNULL(@LastMsg,  @ZeroDate);
    SET @LastMeet = ISNULL(@LastMeet, @ZeroDate);
    SET @LastTask = ISNULL(@LastTask, @ZeroDate);

    -- Tasks: any task assigned to me created after my LastSeenTasksAt
    DECLARE @NewTasks INT = (
        SELECT COUNT(*) FROM Tasks
        WHERE AssignedToUserId = @UserId AND CreatedAt > @LastTask
    );

    -- Meetings the user can see (same membership rules as sp_GetMeetingsForUser)
    DECLARE @NewMeetings INT = 0;
    IF @UserRole = 'Student'
    BEGIN
        SET @NewMeetings = (
            SELECT COUNT(*) FROM Meetings m
            WHERE m.CreatedAt > @LastMeet
              AND (
                  m.StudentId = @UserId
                  OR (m.StudentId IS NULL AND m.LecturerId = @SupervisorId)
              )
        );
    END

    -- Messages the user can see, excluding their own sends
    DECLARE @NewMessages INT = (
        SELECT COUNT(*) FROM Messages m
        WHERE m.SenderId <> @UserId
          AND m.CreatedAt > @LastMsg
          AND (
              -- Direct message TO me
              m.RecipientId = @UserId
              -- Project group chat where I'm a member
              OR (m.ProjectId IS NOT NULL AND EXISTS (
                  SELECT 1 FROM ProjectMembers pm
                  WHERE pm.ProjectId = m.ProjectId AND pm.StudentId = @UserId
              ))
              -- Project group chat where I'm the supervisor (lecturer)
              OR (m.ProjectId IS NOT NULL AND EXISTS (
                  SELECT 1 FROM Projects p
                  WHERE p.ProjectId = m.ProjectId AND p.SupervisorId = @UserId
              ))
              -- Cohort chat: I'm the lecturer for this cohort
              OR m.SupervisorGroupId = @UserId
              -- Cohort chat: I'm a student supervised by this lecturer
              OR (m.SupervisorGroupId IS NOT NULL AND m.SupervisorGroupId = @SupervisorId)
          )
    );

    SELECT @NewMessages AS NewMessages,
           @NewMeetings AS NewMeetings,
           @NewTasks    AS NewTasks;
END;
GO

CREATE OR ALTER PROCEDURE sp_MarkCategorySeen
    @UserId   INT,
    @Category NVARCHAR(20)
AS
BEGIN
    SET NOCOUNT ON;
    IF @Category = N'messages'
        UPDATE Users SET LastSeenMessagesAt = SYSUTCDATETIME() WHERE UserId = @UserId;
    ELSE IF @Category = N'meetings'
        UPDATE Users SET LastSeenMeetingsAt = SYSUTCDATETIME() WHERE UserId = @UserId;
    ELSE IF @Category = N'tasks'
        UPDATE Users SET LastSeenTasksAt = SYSUTCDATETIME() WHERE UserId = @UserId;
    ELSE
        THROW 50501, 'Invalid category. Use messages, meetings, or tasks.', 1;
END;
GO

-- ============ EDIT PROJECT DETAILS (title / description / github) ============
CREATE OR ALTER PROCEDURE sp_UpdateProjectDetails
    @ProjectId   INT,
    @ProjectTitle NVARCHAR(200) = NULL,
    @Description  NVARCHAR(MAX) = NULL,
    @GithubUrl    NVARCHAR(500) = NULL,
    @ClearGithub  BIT           = 0
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE Projects
    SET ProjectTitle = COALESCE(@ProjectTitle, ProjectTitle),
        Description  = COALESCE(@Description, Description),
        GithubUrl    = CASE WHEN @ClearGithub = 1 THEN NULL ELSE COALESCE(@GithubUrl, GithubUrl) END
    WHERE ProjectId = @ProjectId;

    SELECT ProjectId, ProjectTitle, Description, ProjectStatus, SupervisorId, GithubUrl,
           LecturerScore, LecturerReview, ScoredAt, CreatedAt
    FROM Projects WHERE ProjectId = @ProjectId;
END;
GO

-- ============ TASK FETCH BY ID (used for auth checks on update) ============
CREATE OR ALTER PROCEDURE sp_GetTaskById
    @TaskId INT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT t.TaskId, t.ProjectId, t.AssignedToUserId, t.TaskTitle, t.TaskDescription,
           t.TaskStatus, t.SortOrder, t.CreatedAt, p.ProjectTitle
    FROM Tasks t
    LEFT JOIN Projects p ON p.ProjectId = t.ProjectId
    WHERE t.TaskId = @TaskId;
END;
GO
