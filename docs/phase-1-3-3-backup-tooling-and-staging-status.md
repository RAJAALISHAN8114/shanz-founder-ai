# Phase 1.3.3 — Backup tooling and security staging preparation
Date: 2026-12-24
Project: shanz-ai / herkiaykfdmkopuuajkp
Status: PARTIALLY COMPLETE — CODE/DOCUMENTATION DELIVERABLES COMMITTED; LIVE BACKUP/RESTORE GATE OPEN

## Completed deliverables
0. Added a manual-only GitHub Actions workflow at `.github/workflows/encrypted-supabase-backup.yml` plus `docs/phase-1-3-3-android-browser-backup.md`. This provides an Android Chrome route: Founder adds two GitHub Actions secrets, manually starts the workflow, and downloads an encrypted one-day artifact. Workflow was committed and re-fetched from the working branch; it has NOT yet been run.
1. Added `scripts/backup/backup-encrypted.sh`.
   - Requires Supabase CLI v3, Docker, OpenSSL, tar, sha256sum.
   - Prompts for the database URL without echoing it.
   - Exports custom roles, schema, and application data using the documented Supabase CLI commands.
   - Encrypts the archive with OpenSSL AES-256-CBC, PBKDF2 and 200,000 iterations.
   - Uses restrictive local permissions and produces a checksum.
   - Does not store credentials in repository files.
2. Added `scripts/backup/verify-encrypted-backup.sh`.
   - Checks the encrypted archive checksum.
   - Decrypts into a temporary private directory.
   - Verifies archive integrity and the presence of roles.sql, schema.sql, data.sql, and manifest.
   - Explicitly does not claim that a restore has succeeded.
3. Added `scripts/README.md` with run instructions, security boundaries, Android/browser terminal limitation, and restore gate.
4. Added draft SQL `sql/drafts/revoke-trigger-function-api-execute.draft.sql` to revoke API-role EXECUTE on the two trigger-only SECURITY DEFINER functions.
5. Added rollback SQL `sql/drafts/rollback-trigger-function-api-execute.draft.sql`. This intentionally restores PUBLIC EXECUTE and therefore restores the previous exposure; use only with explicit approval.
6. Reviewed the two database function definitions and event trigger metadata:
   - `handle_new_user()` is a SECURITY DEFINER trigger function owned by postgres and inserts a profile on auth user creation.
   - `rls_auto_enable()` is a SECURITY DEFINER event-trigger function owned by postgres.
   - Event trigger `ensure_rls` is enabled for CREATE TABLE, CREATE TABLE AS, and SELECT INTO.
   - The RLS event-trigger function catches errors and logs them; staging tests must confirm newly created public tables actually get RLS enabled.
7. Reviewed `swift-processor` source. It has no request authentication in its current handler; it is an unauthenticated health endpoint that attempts a SELECT 1 database connection test when SUPABASE_DB_URL exists. It currently reports AI engine, JARVIS, and AI Reviewer as not connected. Do not treat this endpoint as a protected Founder API. Review whether it should remain public health-only or require JWT before future deployment.
8. Earlier source review confirmed Founder-ID checks in `ai-builder-engine` and `jarvis-engine`; full adversarial testing remains outstanding.

## Not completed / blocking gates
1. No actual production database dump has been created or downloaded.
2. No restore has been performed into an isolated database; therefore no backup is restore-tested.
3. The GitHub Actions route still requires the Founder to add repository secrets `SUPABASE_DB_URL` and `BACKUP_PASSPHRASE`, then manually run the workflow from GitHub Actions. The assistant cannot read or set GitHub repository secrets through the connected GitHub actions.
4. The workflow has not been run; no encrypted backup artifact exists yet. Check GitHub Actions usage/billing before running and do not enable paid usage.
5. No production SQL, grants, policies, Auth settings, secrets, Edge Functions, or deployments were changed.
6. The SQL permission draft is not an applied migration and has not been tested against signup or DDL event-trigger behaviour.

## Latest read-only production recheck
- 866/866 public tables still have RLS enabled.
- Event trigger `ensure_rls` remains enabled.
- Both SECURITY DEFINER functions remain executable by API roles; the draft has not been applied.
- No production changes were made.

## Acceptance criteria to close Phase 1.3.3
- Run the encrypted backup script against the intended project.
- Verify checksum/decryption/archive.
- Restore into an isolated disposable database and verify representative row counts, schema, functions, triggers, and RLS.
- Confirm Storage objects, Edge Function source, Auth settings, keys/secrets, Realtime configuration, and project settings have separate secure export/restore plans.
- Only then present the permission migration for explicit Founder approval and apply to production after approval.

## Safety statement
This phase is NOT marked fully done. The repository tooling and review drafts are committed, but the actual backup/restore evidence is absent. No production state was changed.
