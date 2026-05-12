-- Student Project Management System — Schema (SQL Server / T-SQL)
--
-- IDEMPOTENT: re-running this script on an existing StudentPMS database is
-- safe. Tables that already exist are left alone (data is preserved).
-- New columns added by later patches live in `add_github_url.sql`.
--
-- To wipe and recreate everything use `reset_database.sql` instead.
--
-- Use sqlcmd or SSMS so that GO batch separators are honored.

SET NOCOUNT ON;
GO

-- =============== USERS ===============
IF OBJECT_ID('dbo.Users', 'U') IS NULL
BEGIN
    CREATE TABLE Users (
        UserId        INT IDENTITY(1,1) PRIMARY KEY,
        FullName      NVARCHAR(150) NOT NULL,
        Email         NVARCHAR(150) NOT NULL UNIQUE,
        PasswordHash  NVARCHAR(255) NOT NULL,
        UserRole      NVARCHAR(20)  NOT NULL
                      CONSTRAINT CK_Users_Role CHECK (UserRole IN ('Student','Lecturer','Admin')),
        IndexNumber   NVARCHAR(50)  NULL,
        SupervisorId  INT           NULL CONSTRAINT FK_Users_Supervisor REFERENCES Users(UserId),
        LastSeenMessagesAt  DATETIME2 NULL,
        LastSeenMeetingsAt  DATETIME2 NULL,
        LastSeenTasksAt     DATETIME2 NULL,
        CreatedAt     DATETIME2 NOT NULL CONSTRAINT DF_Users_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt     DATETIME2 NOT NULL CONSTRAINT DF_Users_UpdatedAt DEFAULT SYSUTCDATETIME()
    );
END
GO

-- =============== PROJECTS ===============
IF OBJECT_ID('dbo.Projects', 'U') IS NULL
BEGIN
    CREATE TABLE Projects (
        ProjectId     INT IDENTITY(1,1) PRIMARY KEY,
        ProjectTitle  NVARCHAR(200) NOT NULL,
        Description   NVARCHAR(MAX) NULL,
        ProjectStatus NVARCHAR(20)  NOT NULL
                      CONSTRAINT DF_Projects_Status DEFAULT 'Proposed'
                      CONSTRAINT CK_Projects_Status CHECK (ProjectStatus IN ('Proposed','Approved','Rejected','Active','Completed')),
        SupervisorId  INT NULL CONSTRAINT FK_Projects_Supervisor REFERENCES Users(UserId),
        GithubUrl     NVARCHAR(500) NULL,
        LecturerScore INT NULL,
        LecturerReview NVARCHAR(MAX) NULL,
        ScoredAt      DATETIME2 NULL,
        CreatedAt     DATETIME2 NOT NULL CONSTRAINT DF_Projects_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt     DATETIME2 NOT NULL CONSTRAINT DF_Projects_UpdatedAt DEFAULT SYSUTCDATETIME()
    );
END
GO

-- =============== PROJECT MEMBERS ===============
IF OBJECT_ID('dbo.ProjectMembers', 'U') IS NULL
BEGIN
    CREATE TABLE ProjectMembers (
        MembershipId  INT IDENTITY(1,1) PRIMARY KEY,
        ProjectId     INT NOT NULL CONSTRAINT FK_PM_Project REFERENCES Projects(ProjectId) ON DELETE CASCADE,
        StudentId     INT NOT NULL CONSTRAINT FK_PM_Student REFERENCES Users(UserId),
        IsLead        BIT NOT NULL CONSTRAINT DF_PM_IsLead DEFAULT 0,
        CreatedAt     DATETIME2 NOT NULL CONSTRAINT DF_PM_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt     DATETIME2 NOT NULL CONSTRAINT DF_PM_UpdatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT UQ_PM_Project_Student UNIQUE (ProjectId, StudentId)
    );
END
GO

-- =============== MILESTONES ===============
IF OBJECT_ID('dbo.Milestones', 'U') IS NULL
BEGIN
    CREATE TABLE Milestones (
        MilestoneId    INT IDENTITY(1,1) PRIMARY KEY,
        ProjectId      INT NOT NULL CONSTRAINT FK_Milestones_Project REFERENCES Projects(ProjectId) ON DELETE CASCADE,
        MilestoneTitle NVARCHAR(200) NOT NULL,
        DueDate        DATE NOT NULL,
        CreatedAt      DATETIME2 NOT NULL CONSTRAINT DF_Milestones_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt      DATETIME2 NOT NULL CONSTRAINT DF_Milestones_UpdatedAt DEFAULT SYSUTCDATETIME()
    );
END
GO

-- =============== TASKS ===============
-- ProjectId is NULL for tasks the lecturer assigns directly to a student
-- (not tied to a specific project).
IF OBJECT_ID('dbo.Tasks', 'U') IS NULL
BEGIN
    CREATE TABLE Tasks (
        TaskId            INT IDENTITY(1,1) PRIMARY KEY,
        ProjectId         INT NULL CONSTRAINT FK_Tasks_Project REFERENCES Projects(ProjectId) ON DELETE CASCADE,
        AssignedToUserId  INT NULL CONSTRAINT FK_Tasks_User REFERENCES Users(UserId),
        TaskTitle         NVARCHAR(200) NOT NULL,
        TaskDescription   NVARCHAR(MAX) NULL,
        TaskStatus        NVARCHAR(20) NOT NULL
                          CONSTRAINT DF_Tasks_Status DEFAULT 'Pending'
                          CONSTRAINT CK_Tasks_Status CHECK (TaskStatus IN ('Pending','InProgress','Done')),
        SortOrder         INT NULL,
        CreatedAt         DATETIME2 NOT NULL CONSTRAINT DF_Tasks_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt         DATETIME2 NOT NULL CONSTRAINT DF_Tasks_UpdatedAt DEFAULT SYSUTCDATETIME()
    );
END
GO

-- =============== MEETINGS ===============
-- StudentId NULL = meeting is for the whole cohort (every student supervised
-- by LecturerId). Set StudentId for a 1-on-1.
IF OBJECT_ID('dbo.Meetings', 'U') IS NULL
BEGIN
    CREATE TABLE Meetings (
        MeetingId    INT IDENTITY(1,1) PRIMARY KEY,
        LecturerId   INT NOT NULL CONSTRAINT FK_Meetings_Lecturer REFERENCES Users(UserId),
        StudentId    INT NULL CONSTRAINT FK_Meetings_Student REFERENCES Users(UserId),
        Title        NVARCHAR(200) NOT NULL,
        Description  NVARCHAR(MAX) NULL,
        ScheduledAt  DATETIME2 NOT NULL,
        CreatedAt    DATETIME2 NOT NULL CONSTRAINT DF_Meetings_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt    DATETIME2 NOT NULL CONSTRAINT DF_Meetings_UpdatedAt DEFAULT SYSUTCDATETIME()
    );
END
GO

-- =============== SUBMISSIONS ===============
IF OBJECT_ID('dbo.Submissions', 'U') IS NULL
BEGIN
    CREATE TABLE Submissions (
        SubmissionId      INT IDENTITY(1,1) PRIMARY KEY,
        ProjectId         INT NOT NULL CONSTRAINT FK_Submissions_Project REFERENCES Projects(ProjectId) ON DELETE CASCADE,
        StudentId         INT NOT NULL CONSTRAINT FK_Submissions_Student REFERENCES Users(UserId),
        FileUrl           NVARCHAR(500) NULL,
        SubmissionUrl     NVARCHAR(500) NULL,
        Comments          NVARCHAR(MAX) NULL,
        LecturerFeedback  NVARCHAR(MAX) NULL,
        FeedbackAt        DATETIME2 NULL,
        Score             INT NULL,
        VersionNumber     INT NOT NULL,
        CreatedAt         DATETIME2 NOT NULL CONSTRAINT DF_Submissions_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt         DATETIME2 NOT NULL CONSTRAINT DF_Submissions_UpdatedAt DEFAULT SYSUTCDATETIME()
    );
END
GO

-- =============== MESSAGES ===============
IF OBJECT_ID('dbo.Messages', 'U') IS NULL
BEGIN
    CREATE TABLE Messages (
        MessageId          INT IDENTITY(1,1) PRIMARY KEY,
        SenderId           INT NOT NULL CONSTRAINT FK_Messages_Sender REFERENCES Users(UserId),
        ProjectId          INT NULL CONSTRAINT FK_Messages_Project REFERENCES Projects(ProjectId) ON DELETE CASCADE,
        RecipientId        INT NULL CONSTRAINT FK_Messages_Recipient REFERENCES Users(UserId),
        SupervisorGroupId  INT NULL CONSTRAINT FK_Messages_SupervisorGroup REFERENCES Users(UserId),
        Content            NVARCHAR(MAX) NOT NULL,
        CreatedAt          DATETIME2 NOT NULL CONSTRAINT DF_Messages_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt          DATETIME2 NOT NULL CONSTRAINT DF_Messages_UpdatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT CK_Messages_Target CHECK (ProjectId IS NOT NULL OR RecipientId IS NOT NULL OR SupervisorGroupId IS NOT NULL)
    );
END
GO

-- =============== GRADING RUBRICS ===============
IF OBJECT_ID('dbo.GradingRubrics', 'U') IS NULL
BEGIN
    CREATE TABLE GradingRubrics (
        RubricId     INT IDENTITY(1,1) PRIMARY KEY,
        CriteriaName NVARCHAR(150) NOT NULL,
        MaxPoints    INT NOT NULL CONSTRAINT CK_Rubrics_MaxPoints CHECK (MaxPoints > 0),
        CreatedAt    DATETIME2 NOT NULL CONSTRAINT DF_Rubrics_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt    DATETIME2 NOT NULL CONSTRAINT DF_Rubrics_UpdatedAt DEFAULT SYSUTCDATETIME()
    );
END
GO

-- =============== EVALUATIONS ===============
IF OBJECT_ID('dbo.Evaluations', 'U') IS NULL
BEGIN
    CREATE TABLE Evaluations (
        EvaluationId  INT IDENTITY(1,1) PRIMARY KEY,
        ProjectId     INT NOT NULL CONSTRAINT FK_Evaluations_Project REFERENCES Projects(ProjectId) ON DELETE CASCADE,
        StudentId     INT NOT NULL CONSTRAINT FK_Evaluations_Student REFERENCES Users(UserId),
        RubricId      INT NOT NULL CONSTRAINT FK_Evaluations_Rubric REFERENCES GradingRubrics(RubricId),
        Score         DECIMAL(5,2) NOT NULL,
        Feedback      NVARCHAR(MAX) NULL,
        CreatedAt     DATETIME2 NOT NULL CONSTRAINT DF_Evaluations_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt     DATETIME2 NOT NULL CONSTRAINT DF_Evaluations_UpdatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT UQ_Evaluations UNIQUE (ProjectId, StudentId, RubricId)
    );
END
GO

-- =============== NOTIFICATIONS ===============
IF OBJECT_ID('dbo.Notifications', 'U') IS NULL
BEGIN
    CREATE TABLE Notifications (
        NotificationId    INT IDENTITY(1,1) PRIMARY KEY,
        UserId            INT NOT NULL CONSTRAINT FK_Notifications_User REFERENCES Users(UserId) ON DELETE CASCADE,
        NotificationType  NVARCHAR(50) NOT NULL,
        Message           NVARCHAR(MAX) NOT NULL,
        IsSeen            BIT NOT NULL CONSTRAINT DF_Notifications_IsSeen DEFAULT 0,
        CreatedAt         DATETIME2 NOT NULL CONSTRAINT DF_Notifications_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt         DATETIME2 NOT NULL CONSTRAINT DF_Notifications_UpdatedAt DEFAULT SYSUTCDATETIME()
    );
END
GO

-- =============== UpdatedAt triggers ===============
-- CREATE OR ALTER means re-running this section is safe; data is not touched.
CREATE OR ALTER TRIGGER trg_Users_Update ON Users AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE u SET UpdatedAt = SYSUTCDATETIME()
    FROM Users u INNER JOIN inserted i ON u.UserId = i.UserId;
END;
GO

CREATE OR ALTER TRIGGER trg_Projects_Update ON Projects AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE p SET UpdatedAt = SYSUTCDATETIME()
    FROM Projects p INNER JOIN inserted i ON p.ProjectId = i.ProjectId;
END;
GO

CREATE OR ALTER TRIGGER trg_ProjectMembers_Update ON ProjectMembers AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE pm SET UpdatedAt = SYSUTCDATETIME()
    FROM ProjectMembers pm INNER JOIN inserted i ON pm.MembershipId = i.MembershipId;
END;
GO

CREATE OR ALTER TRIGGER trg_Milestones_Update ON Milestones AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE m SET UpdatedAt = SYSUTCDATETIME()
    FROM Milestones m INNER JOIN inserted i ON m.MilestoneId = i.MilestoneId;
END;
GO

CREATE OR ALTER TRIGGER trg_Tasks_Update ON Tasks AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE t SET UpdatedAt = SYSUTCDATETIME()
    FROM Tasks t INNER JOIN inserted i ON t.TaskId = i.TaskId;
END;
GO

CREATE OR ALTER TRIGGER trg_Submissions_Update ON Submissions AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE s SET UpdatedAt = SYSUTCDATETIME()
    FROM Submissions s INNER JOIN inserted i ON s.SubmissionId = i.SubmissionId;
END;
GO

CREATE OR ALTER TRIGGER trg_Messages_Update ON Messages AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE m SET UpdatedAt = SYSUTCDATETIME()
    FROM Messages m INNER JOIN inserted i ON m.MessageId = i.MessageId;
END;
GO

CREATE OR ALTER TRIGGER trg_GradingRubrics_Update ON GradingRubrics AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE g SET UpdatedAt = SYSUTCDATETIME()
    FROM GradingRubrics g INNER JOIN inserted i ON g.RubricId = i.RubricId;
END;
GO

CREATE OR ALTER TRIGGER trg_Evaluations_Update ON Evaluations AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE e SET UpdatedAt = SYSUTCDATETIME()
    FROM Evaluations e INNER JOIN inserted i ON e.EvaluationId = i.EvaluationId;
END;
GO

CREATE OR ALTER TRIGGER trg_Notifications_Update ON Notifications AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE n SET UpdatedAt = SYSUTCDATETIME()
    FROM Notifications n INNER JOIN inserted i ON n.NotificationId = i.NotificationId;
END;
GO
