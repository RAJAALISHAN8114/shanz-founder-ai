# Phase 1.3.3 — Recovery Inventory and Security Review

Status: read-only inventory captured. No production settings, database policies, functions, or secrets were changed.

## Project health snapshot
- Project: `shanz-ai` (`herkiaykfdmkopuuajkp`).
- Status: `ACTIVE_HEALTHY`.
- PostgreSQL: 17.12.
- Development branches: none found.
- Migration history returned by the connected project API: none listed. This does not prove the database has no schema objects; it means no migration records were returned by that endpoint.

## Edge Function inventory
Nine active functions were listed:
- `jarvis-engine` — version 13 — JWT verification currently false.
- `swift-processor` — version 8 — JWT verification currently false.
- `ai-engine` — version 6 — JWT verification true.
- `smart-service` — version 5 — JWT verification true.
- `smooth-responder` — version 5 — JWT verification true.
- `gemini-test` — version 4 — JWT verification true.
- `swift-task` — version 5 — JWT verification true.
- `quick-task` — version 5 — JWT verification true.
- `ai-builder-engine` — version 5 — JWT verification currently false.

JWT-disabled functions require careful source-level review to confirm they implement their own strong authentication and authorization. Do not toggle JWT verification without reviewing clients and function code; doing so may break production.

## Supabase issue scan (warning severity)
The current project issue scan returned:
- Two exposed `SECURITY DEFINER` functions callable by `anon` and authenticated roles: `public.handle_new_user()` and `public.rls_auto_enable()`.
- Leaked-password protection is disabled.
- RLS initialization-plan performance findings affect many policies (746 affected).
- Multiple permissive policy findings affect 8 policy/action cases across two tables.

These are findings to investigate, not proof of an exploit. Do not apply automatic policy changes. First inspect function definitions, call paths, current grants, policies, and application dependencies, then prepare a reviewed migration for isolated testing and Founder approval.

## Backup coverage gaps
The encrypted database artifact does not include:
- Storage object files.
- Edge Function source and deployment configuration.
- Auth provider settings and other Auth project-level configuration.
- API keys, database passwords, backup passphrase, or other secrets.
- Realtime configuration and all project-level settings.
- A complete Supabase project recreation package.

## Recovery plan (next)
1. Download the current encrypted GitHub artifact before expiry and store it in a private location. Do not share the passphrase or decrypted export.
2. Export Edge Function source for all nine functions and store it in a private repository/archive; review JWT configuration and environment-variable names (never values).
3. Record Auth provider settings, redirect URLs, SMTP configuration, site URL, MFA settings, and relevant Auth configuration without exporting secrets into Git.
4. Inventory Storage buckets and object counts; separately export object files to private storage using an authorized method.
5. Record Realtime publication/configuration and project-level settings.
6. Provision an isolated restore target only after the Founder explicitly approves the quoted cost. Current branch quote: USD 0.01344 per hour; charges recur hourly while the branch exists. No branch has been created.
7. Restore database into that isolated target and validate schema, data counts, functions, triggers, extensions and RLS before any production security migration.

## Workflow maintenance
The backup workflow now uses `supabase/setup-cli@v3`, the currently documented action major, replacing deprecated `@v1`. CLI version input remains `latest` as before; this action upgrade does not intentionally change the database dump commands. A new manual run is required to verify the action update.
