# Phase 1.3.3 — Free backup tooling and security staging package

Status: IMPLEMENTATION PACKAGE PREPARED; LIVE BACKUP AND RESTORE TEST STILL BLOCKED.

## Deliverables in this folder
- `backup-encrypted.sh`: exports custom roles, schema, and data with Supabase CLI v3; encrypts the archive with OpenSSL; stores output under a private local folder with restrictive permissions.
- `verify-encrypted-backup.sh`: verifies checksum, decrypts into a temporary directory, and confirms the required dump files are present.
- `security/revoke-trigger-function-api-execute.draft.sql`: reviewed draft to remove API-role EXECUTE from two trigger-only SECURITY DEFINER functions.
- `security/rollback-trigger-function-api-execute.draft.sql`: rollback grant statements; intentionally restores public exposure.

## Run from a trusted computer or browser-based development environment
Requirements: Supabase CLI v3, Docker runtime, OpenSSL, tar, sha256sum, and a secure place to keep the encrypted output. The Supabase CLI runs pg_dump in a container, so Docker must actually be available.

1. Open this repository branch: `phase-1-3-free-hardening`.
2. Use a trusted computer terminal, or a browser-based Codespace only after checking your GitHub free quota/billing settings. Do not enable paid usage.
3. Run `bash scripts/backup/backup-encrypted.sh`.
4. Paste the database connection string only into the hidden terminal prompt. Never paste it into ChatGPT, a GitHub file, a commit, or a workflow log.
5. Choose a strong unique OpenSSL passphrase and keep it separately in a password manager.
6. Download the resulting `.tar.gz.enc` and `.sha256` files to private storage. Never upload them to this public repository.
7. Run `bash scripts/backup/verify-encrypted-backup.sh path/to/file.tar.gz.enc`.
8. A successful integrity check is NOT a restore test. Restore into an isolated disposable local database and verify representative row counts, functions, triggers, and RLS before calling the backup restore-tested.

## Important scope and exclusions
The database data export includes Auth user data, including password hashes, MFA factor secrets, and active refresh tokens. Treat the encrypted archive as highly sensitive personal data.
The logical dump includes project-owned schemas such as `public`, their tables/data, RLS policies, database functions, triggers, and Auth/Storage table data. It does not include Storage object files, managed Auth/Storage schema definitions, custom policies/triggers on managed schemas, Edge Function source, Auth provider settings, API keys/secrets, Realtime configuration, or all project-level settings. Back those up separately using private exports and secure storage. Never put secrets or user data in this public repository.

## Android-only limitation
The scripts are ready in the repository, but a phone browser is not itself a Docker/CLI runtime. A browser-based Codespace may provide a Linux terminal and Docker, but availability/quota must be checked in GitHub first; this assistant did not create one or incur charges. If Docker is unavailable, the backup cannot be produced by these scripts in that environment.

## Security migration gate
Do not apply the SQL draft to production until:
- encrypted dump exists and checksum passes;
- restore is tested in an isolated environment;
- signup/profile trigger and automatic RLS event trigger are tested;
- all callers/dependencies are checked;
- Founder explicitly approves the production change.

## Current result
Scripts and SQL drafts are prepared and versioned. No database backup file was created, no restore was run, and no production database/auth/function setting was changed.
