-- =====================================================================
-- ⚠ DESTRUCTIVE: this script DELETES every table and all data in
-- StudentPMS. Only run this when you genuinely want to wipe and start
-- over. After running it, re-run schema.sql, procedures.sql, then
-- seed_admin.sql to rebuild a fresh database.
--
-- Day-to-day setup uses schema.sql alone — that script is idempotent
-- and never drops data.
-- =====================================================================

SET NOCOUNT ON;
GO

-- Drop in dependency order
IF OBJECT_ID('dbo.Notifications',  'U') IS NOT NULL DROP TABLE dbo.Notifications;
IF OBJECT_ID('dbo.Evaluations',    'U') IS NOT NULL DROP TABLE dbo.Evaluations;
IF OBJECT_ID('dbo.GradingRubrics', 'U') IS NOT NULL DROP TABLE dbo.GradingRubrics;
IF OBJECT_ID('dbo.Messages',       'U') IS NOT NULL DROP TABLE dbo.Messages;
IF OBJECT_ID('dbo.Submissions',    'U') IS NOT NULL DROP TABLE dbo.Submissions;
IF OBJECT_ID('dbo.Meetings',       'U') IS NOT NULL DROP TABLE dbo.Meetings;
IF OBJECT_ID('dbo.Tasks',          'U') IS NOT NULL DROP TABLE dbo.Tasks;
IF OBJECT_ID('dbo.Milestones',     'U') IS NOT NULL DROP TABLE dbo.Milestones;
IF OBJECT_ID('dbo.ProjectMembers', 'U') IS NOT NULL DROP TABLE dbo.ProjectMembers;
IF OBJECT_ID('dbo.Projects',       'U') IS NOT NULL DROP TABLE dbo.Projects;
IF OBJECT_ID('dbo.Users',          'U') IS NOT NULL DROP TABLE dbo.Users;
GO
