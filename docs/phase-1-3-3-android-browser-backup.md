# Browser-triggered encrypted backup

A manual GitHub Actions workflow is committed on the working branch at `.github/workflows/encrypted-supabase-backup.yml`. GitHub's `workflow_dispatch` requires the workflow file to be present on the repository's default branch before it can be manually dispatched. This working-branch workflow is therefore prepared but not yet runnable until it is reviewed and merged to the default branch.

## Before running
In the repository's GitHub Settings → Secrets and variables → Actions, add exactly two repository secrets:
- `SUPABASE_DB_URL`: the database connection string from Supabase Connect. Do not put it in chat, issues, commits, or workflow YAML.
- `BACKUP_PASSPHRASE`: a strong unique passphrase used only to encrypt the backup. Store it separately in a password manager. Do not use the database password as the encryption passphrase.

After the workflow has been reviewed and merged to the default branch, open Actions → “Encrypted Supabase backup (manual)” → Run workflow. The workflow is manual-only; it does not run on pushes or on a schedule. It exports custom roles, schema, and database data on a GitHub-hosted Ubuntu runner, encrypts the archive, removes plaintext files from the runner workspace, and uploads only encrypted ciphertext plus its checksum as a one-day artifact.

## Sensitive data and scope
The updated export is explicitly restricted to the user-managed `public` schema. It does NOT include Auth users/password hashes/MFA/refresh tokens, Storage objects or managed Storage tables, Auth/Storage/Realtime/Vault schemas, extension-managed schemas, Edge Function source, Auth provider settings, API keys/secrets, or project-level settings. Treat the encrypted archive as sensitive, but do not call it a full Supabase project backup. Auth identities and the other excluded services require separate recovery procedures.

## Download from Android Chrome
Open the successful workflow run → Artifacts → download `shanz-supabase-encrypted-backup`. Keep the encrypted archive, checksum, and passphrase private. This is a public repository; do not assume an artifact is private. Never upload the passphrase or decrypted SQL files to this repository.

## Verification and restore
Verify the checksum and decrypt the archive using the matching OpenSSL parameters and passphrase, then restore into an isolated disposable database only. A successful workflow run or checksum does not prove a successful restore. Phase 1.3.3 remains open until restore verification is completed.

## Cost and security notes
The workflow uses GitHub-hosted standard Ubuntu runners and is manual-only. Check repository Actions settings and account usage limits before running; do not enable paid usage. Artifacts are retained for one day to minimize exposure and storage. The workflow does not change Supabase production state. The connected GitHub tools cannot read or set repository Actions secrets. This assistant has not merged the PR or dispatched a workflow run; merge remains subject to explicit Founder approval.
