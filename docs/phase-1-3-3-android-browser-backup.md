# Browser-triggered encrypted backup

A manual GitHub Actions workflow is committed on the working branch at `.github/workflows/encrypted-supabase-backup.yml`. GitHub's `workflow_dispatch` requires the workflow file to be present on the repository's default branch before it can be manually dispatched. This working-branch workflow is therefore prepared but not yet runnable until it is reviewed and merged to the default branch.

## Before running
In the repository's GitHub Settings → Secrets and variables → Actions, add exactly two repository secrets:
- `SUPABASE_DB_URL`: the database connection string from Supabase Connect. Do not put it in chat, issues, commits, or workflow YAML.
- `BACKUP_PASSPHRASE`: a strong unique passphrase used only to encrypt the backup. Store it separately in a password manager. Do not use the database password as the encryption passphrase.

After the workflow has been reviewed and merged to the default branch, open Actions → “Encrypted Supabase backup (manual)” → Run workflow. The workflow is manual-only; it does not run on pushes or on a schedule. It exports roles/schema/data on a GitHub-hosted Ubuntu runner, encrypts the archive, removes plaintext files from the runner workspace, and uploads only encrypted ciphertext plus its checksum as a one-day artifact.

## Download from Android Chrome
Open the successful workflow run → Artifacts → download `shanz-supabase-encrypted-backup`. Keep the downloaded encrypted archive and checksum private. Since this repository is public, the artifact may be visible to anyone while it exists; the artifact contains encrypted ciphertext only. Never upload the passphrase or decrypted SQL files to this repository.

## Verification and restore
Verify the checksum and decrypt the archive using the matching OpenSSL parameters and passphrase, then restore into an isolated disposable database only. A successful workflow run or checksum does not prove a successful restore. Phase 1.3.3 remains open until restore verification is completed.

## Cost and security notes
The workflow uses GitHub-hosted standard Ubuntu runners and is manual-only. Check repository Actions settings and account usage limits before running; do not enable paid usage. Artifacts are retained for one day to minimize exposure and storage. The workflow does not change Supabase production state. The connected GitHub tools available in this session cannot create/update repository Actions secrets, merge this branch to the default branch, or dispatch a new workflow run; those actions have not been performed.
