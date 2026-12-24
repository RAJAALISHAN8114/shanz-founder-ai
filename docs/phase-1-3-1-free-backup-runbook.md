# Phase 1.3.1 — Free Backup & Export Runbook

Status: first encrypted production database backup successfully created, verified by the workflow, uploaded to GitHub Actions, and downloaded for ZIP-content inspection. Isolated restore validation remains pending (tracked in [Phase 1.3.2](phase-1-3-2-restore-validation.md)).

## Verified project state
- Supabase project: `shanz-ai` (`herkiaykfdmkopuuajkp`).
- PostgreSQL version observed during preparation: 17.12.
- The successful backup used Supabase CLI 3.8.0 and the Session Pooler connection string.
- Supabase Free plan does not provide automatic daily database backups.

## Successful backup evidence
- GitHub Actions run: #3, ID `51453607403`.
- Job ID: `159019879018`.
- Artifact: `shanz-supabase-encrypted-backup`, ID `17715684908`.
- Artifact ZIP: `shanz-supabase-encrypted-backup.zip`.
- Workflow confirmed encryption, decryption, archive integrity, required-file checks, and checksum verification before upload.
- Artifact upload completed successfully; the downloaded ZIP was inspected and contains only the encrypted archive and its SHA-256 checksum.
- Artifact retention is 1 day. Download and store it securely before expiry.

## Backup workflow contents
The workflow exports custom roles, schema, and data, packages them into a tar.gz archive, encrypts the archive using OpenSSL AES-256-CBC with PBKDF2, verifies decryption/archive contents/checksum, and uploads only the encrypted archive and checksum.

## Sensitive-data handling and exact scope
- The data export includes Auth user data. Treat the archive as highly sensitive personal data.
- The dump includes project-owned schemas, tables/data, RLS policies, database functions, triggers, and Auth/Storage table data.
- The dump does NOT include Storage object files, managed Auth/Storage schema definitions, custom policies/triggers on managed schemas, Edge Function source, Auth provider settings, API keys/secrets, Realtime configuration, or all project-level settings. These need separate recovery procedures.
- Keep the encrypted artifact private. Do not commit decrypted dumps or secrets to this public GitHub repository.
- Never paste database passwords or backup passphrases into chat.
- The database password previously shared in chat should be considered compromised and rotated; use only the replacement value stored in GitHub Secrets.

## Restore verification plan
The workflow's internal decrypt/archive/checksum test is successful, but it is not a full database restore test. A backup is not fully restore-validated until restored into an isolated test database and representative table counts, functions, triggers, extensions, and RLS policies are checked. Never restore over production.

## Current status / next action
- Backup creation and encrypted artifact upload: COMPLETE.
- Isolated restore test: PENDING. No development branches currently exist. Creating a Supabase branch or separate project may incur charges; get a cost quote and Founder approval before creating one.
- Recovery procedures for Storage objects, Edge Function source, Auth provider settings, secrets, Realtime and project settings: PENDING.
- Production schema, grants, policies, Auth settings and Edge Functions have not been changed as part of this backup work.
