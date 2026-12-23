# Phase 1.3 — Free-First Implementation & Security Hardening

## Cost and safety decision
- Do not create a Supabase development branch: it has a quoted recurring compute cost.
- Use the existing GitHub repository branch `phase-1-3-free-hardening` for version-controlled SQL migration drafts and review.
- Keep the existing Supabase production project unchanged until a reliable backup/export and rollback path is verified.
- No paid resources, subscriptions, or new cloud projects are authorized by this plan.

## Current verified baseline
- Supabase project: existing production project (ACTIVE_HEALTHY at last check).
- No Supabase migration history was recorded at the time of the audit.
- No Supabase development branches existed at the time of the audit.
- The functions `public.handle_new_user()` and `public.rls_auto_enable()` are attached to active database triggers.
- Both functions were reported executable by anon/authenticated roles; effective grants (including PUBLIC inheritance) must be inspected before any change.
- Existing security/performance advisories require targeted review; do not bulk-edit policies.

## Free-first work sequence
1. Verify available free/manual backup and export options from the existing Supabase dashboard; do not assume a development branch is a backup.
2. Capture a read-only schema, roles, grants, trigger, policy, and function baseline; store only non-secret SQL/documentation in this repository.
3. Create reviewed migration drafts on this GitHub branch. Never commit API keys, JWTs, passwords, database URLs containing credentials, or user data.
4. Validate proposed changes against trigger behavior, especially signup/profile creation and automatic RLS enablement.
5. Review high-impact RLS warnings individually and prepare minimal, reversible fixes.
6. Validate Auth settings and Edge Function JWT/custom Founder authentication without weakening access controls.
7. Apply only after a verified backup/rollback path and explicit Founder approval; independently re-check security, performance, and application behavior.

## Explicit exclusions
- No Supabase paid development branch.
- No production schema, grants, RLS policies, Auth settings, or Edge Functions changed by creating this plan.
- No production deployment or migration until separately approved.
