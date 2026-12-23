# SHANZ AI — Phase 1.3 Read-only Infrastructure Inventory

Date: 2026-12-24
Supabase project: shanz-ai
Project ID: herkiaykfdmkopuuajkp
Plan: Free
Region: ap-southeast-1
Database: PostgreSQL 17.12

## Database structure
- Public base tables: 866
- Public RLS policies: 870
- Public tables with RLS enabled: 866
- Public schema functions: 2
- Public ordinary table triggers: 0 (event triggers are separate and were previously identified)
- Supabase migration history returned: 0 migrations

## Edge Functions
All 9 listed functions are ACTIVE:
- smart-service — verify_jwt=true
- swift-task — verify_jwt=true
- ai-builder-engine — verify_jwt=false
- quick-task — verify_jwt=true
- swift-processor — verify_jwt=false
- smooth-responder — verify_jwt=true
- gemini-test — verify_jwt=true
- jarvis-engine — verify_jwt=false
- ai-engine — verify_jwt=true

The three functions with verify_jwt=false require a documented authentication review before any setting changes. Do not assume they are publicly exploitable; custom application authentication must be reviewed.

## Existing populated application tables observed
- profiles: 1 row
- shanz_agents: 10 rows
- jarvis_departments: 6 rows
- jarvis_workers: 10 rows
- jarvis_autonomy_settings: 10 rows
- jarvis_ai_policies: 7 rows
- shanz_cloud_providers: 8 rows
- shanz_jarvis_conversations: 2 rows
- shanz_jarvis_messages: 152 rows
- shanz_jarvis_project_memory: 1 row
- shanz_cloud_heartbeat: 1 row

Counts are metadata only; no user row contents were exported.

## Extensions
The database extension inventory was retrieved. Installed extensions reported include pgcrypto, uuid-ossp, supabase_vault, pg_stat_statements, and plpgsql. The API also lists available-but-not-installed extensions; those must not be treated as installed.

## Known outstanding security findings (from Supabase advisor)
- 2 SECURITY DEFINER functions flagged for execution grants to anon/authenticated: public.handle_new_user() and public.rls_auto_enable(); effective grants and intended callers still need careful review.
- Leaked password protection is disabled.
- 746 RLS initplan performance warnings.
- 8 multiple permissive policy warnings.

## Backup status — NOT COMPLETE
- No restorable database dump was created or downloaded.
- Supabase Free plan does not provide automatic daily database backups.
- No direct database dump/export-download tool is available in the connected actions used for this inspection.
- A full backup still requires an export path (for example, Supabase CLI + Docker on a computer, or another supported backup workflow) and a restore test.
- This inventory is NOT a database backup and cannot restore the project.

## Safety boundary
This was a read-only inventory. No production database rows, schema, policies, secrets, Edge Functions, or deployment settings were changed.
