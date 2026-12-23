# Phase 1.3.1 — Free Backup & Export Runbook

Status: backup method verified; an actual production dump has NOT yet been created.

## Verified project state
- Supabase project `shanz-ai` is ACTIVE_HEALTHY.
- PostgreSQL version: 17.12.
- Supabase Free plan projects do not receive automatic daily database backups. Supabase recommends regular manual exports with the Supabase CLI.
- The current ChatGPT Supabase connection exposes SQL and project-management actions, but no database dump/download or backup-creation action. A read-only SQL query is not a backup.

## Approved zero-cost backup method
Use Supabase CLI `db dump` from a trusted computer with Docker installed. Keep backup files in private local storage or a private storage destination. Never commit production data dumps to this public GitHub repository, a public artifact, or a public bucket.

Use CLI v3 syntax. CLI v3 database commands target local by default; explicitly pass `--remote` to target the hosted database. Confirm the printed target before running.

### 1. Export custom roles
```sh
supabase db dump --remote="$SUPABASE_DB_URL" -f roles.sql --role-only
```

### 2. Export schema
```sh
supabase db dump --remote="$SUPABASE_DB_URL" -f schema.sql
```

### 3. Export data
```sh
supabase db dump --remote="$SUPABASE_DB_URL" -f data.sql --use-copy --data-only -x "storage.buckets_vectors" -x "storage.vector_indexes" -x "storage.buckets_analytics"
```

The exclusions follow Supabase's current platform-to-self-hosted export example. Review CLI output and verify all three files are non-empty.

## Sensitive-data handling and exact scope
- The data export includes Auth user data, including password hashes, MFA factor secrets, and active refresh tokens. Treat the archive as highly sensitive personal data.
- The dump includes project-owned schemas such as `public`, their tables/data, RLS policies, database functions, triggers, and Auth/Storage table data.
- The dump does NOT include the managed Auth/Storage schema definitions, custom policies/triggers on managed Auth/Storage tables, Storage object files, Edge Function source, Auth provider settings, API keys/secrets, Realtime configuration, or all project-level settings. These need separate export/configuration steps.
- Keep files private; restrict access; do not send them in chat or commit them to Git.
- Store database connection strings and passwords only in a trusted secret manager or local environment variable. Never paste them into a public issue, workflow file, commit, or chat.
- Custom role passwords are not included; document a secure password-reset process separately.

## Restore verification plan
A backup is not considered verified until it has been restored into an isolated test database and key tables, row counts, functions, triggers and RLS policies have been checked. Do not test a restore over production.

## Current blockers / next action
- No backup file has been generated or downloaded by this assistant.
- The Founder must run the CLI export on a trusted computer, or provide an approved private backup destination and credentials through that provider's secure connection flow (never in chat).
- Until a private backup exists and a restore test is verified, production schema, grants, policies, Auth settings and Edge Functions remain unchanged.
