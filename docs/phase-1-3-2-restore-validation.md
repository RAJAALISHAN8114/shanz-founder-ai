# Phase 1.3.2 — Restore Validation

Status: encrypted backup created and internally verified; isolated restore test is still pending.

## Verified backup artifact
- Repository: `RAJAALISHAN8114/shanz-founder-ai`
- Workflow run: `51453607403` (run #3, latest retry succeeded)
- Job: `159019879018`
- Artifact: `shanz-supabase-encrypted-backup`
- Artifact ID: `17715684908`
- Artifact file: `shanz-supabase-encrypted-backup.zip`
- Retention: 1 day (download and store securely before expiry)
- ZIP contents inspected: encrypted `.tar.gz.enc` archive and matching `.sha256` file only.
- Workflow log confirms encryption, decryption, archive integrity, required-file checks and checksum verification passed before upload.
- Workflow log confirms artifact upload completed successfully.

## What this proves — and what it does not
The artifact exists and the workflow successfully decrypted its own encrypted archive, listed/extracted the tar archive, checked required files and checked the checksum before upload. The downloaded ZIP container was also inspected and contains only the encrypted archive plus checksum.

This is NOT yet a full restore test. No isolated restore database exists. The Supabase project currently has no development branches. Do not restore over production. Creating a Supabase branch or separate project may incur compute or other charges, so obtain an explicit cost quote and Founder approval before creating one. Do not use production as a restore target.

## Restore acceptance checklist
- [ ] Create/obtain an isolated restore target with confirmed zero cost or explicit Founder approval for any cost.
- [ ] Retrieve the encrypted artifact and checksum from GitHub before the 1-day retention expires; store it privately.
- [ ] Decrypt with the GitHub secret `BACKUP_PASSPHRASE` in a trusted environment; never disclose it in chat or commit it.
- [ ] Verify checksum and archive contents.
- [ ] Restore roles, schema and data to the isolated target using a compatible PostgreSQL/Supabase restore process.
- [ ] Verify representative table row counts, database functions, triggers, extensions and RLS policies.
- [ ] Record restore results and any omissions before marking Phase 1.3.2 complete.

## Known backup scope exclusions
The archive manifest states that it does not include Storage object files, managed Auth/Storage schema definitions, custom policies/triggers on managed schemas, Edge Function source, Auth provider settings, API keys/secrets, Realtime configuration or all project-level settings. These require separate recovery/export procedures.

## Remaining workflow maintenance
The successful run still reports a Node.js 20 deprecation warning for GitHub Actions dependencies. This is a maintenance warning, not the cause of the earlier connection-string failure. Update/pin compatible action versions in a separate reviewed change; do not alter the successful backup workflow without checking current upstream compatibility.

## Zero-cost restore validation path (added 2026-12-24)

A separate manual workflow was added at `.github/workflows/free-restore-validation.yml`.
It downloads the existing encrypted backup artifact from the specified GitHub Actions run,
checks its SHA-256 checksum, decrypts it using the repository secret
`BACKUP_PASSPHRASE`, and attempts a restore into an ephemeral PostgreSQL 17 service
on a GitHub-hosted runner. The temporary database is destroyed when the job ends.
It does not connect to or modify the production Supabase project and does not create
a Supabase branch or project.

To run it: GitHub repository → Actions → "Free isolated Supabase restore validation"
→ Run workflow → keep backup run ID `51453607403` → Run workflow.
This workflow requires the encrypted artifact to remain available and the existing
`BACKUP_PASSPHRASE` Actions secret. A successful job is the evidence required
before marking the database restore validation complete. If PostgreSQL restore
fails due to Supabase-specific extensions or roles, preserve the logs and adapt
the temporary restore environment; do not fall back to production or paid resources.

## Corrected backup and restore scope — 2026-12-24

The earlier restore failures were caused by attempting to import platform-managed Auth data into a temporary Supabase image whose Auth schema version did not match the hosted project. The failures included a missing `auth.custom_oauth_providers` relation and a missing `auth.users.email_confirmed_at` column.

The strategy has now been corrected:
- Backup script exports schema and data explicitly from `public` only.
- Supabase-managed Auth, Storage, Realtime, Vault, and extension-managed schemas are excluded from this database archive.
- Restore validation accepts `public` COPY blocks only. Legacy `auth.*` COPY blocks from older artifacts are discarded; any other unexpected non-public COPY schema is rejected.
- This avoids claiming that Auth identities or other managed services are included. They require separate recovery procedures.

Verified GitHub changes:
- Backup scope commit: `f5737653216ba7b373d2bfa157476c6805ce5762`
- Restore workflow hardening: `ade4f86da6b69ec422cf1079cbb9238bb4e325c5`
- Public application-table assertion: `d9787adefd84cca28f200bd1b6771975367af15f`
- Backup scope documentation: `c5b5730740619ecefc1e9134af282c029e60e104`
- Android backup documentation: `92ca405c66a769f6b07cfd573466a81e53726c2b`

The old artifact from run `51630772035` was created before the new public-only backup scope and must not be used as final validation of the corrected backup. A fresh manual encrypted backup is required, followed by a restore-validation run using that new backup run ID.

**Status:** code changes committed and fetched back for verification; no new backup/restore run has yet executed. Do not mark restore validation complete until the fresh artifact passes the isolated restore and the resulting public-schema tables/objects are checked. Production has not been modified.
