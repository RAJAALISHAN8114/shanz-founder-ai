#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

# SHANZ TECH — Supabase Free manual encrypted backup
# Requires: Supabase CLI v3, Docker, OpenSSL, tar, sha256sum.
# Never enable shell tracing (set -x); the database URL is sensitive.

for cmd in supabase docker openssl tar sha256sum; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Missing required command: $cmd" >&2; exit 1; }
done

echo "Checking Docker runtime..."
docker info >/dev/null

if [[ -z "${SUPABASE_DB_URL:-}" ]]; then
  read -r -s -p "Paste the Supabase database connection string (input hidden): " SUPABASE_DB_URL
  echo
fi
[[ -n "${SUPABASE_DB_URL:-}" ]] || { echo "Database URL is required." >&2; exit 1; }

OUT_DIR="${BACKUP_OUT_DIR:-./private-backups}"
mkdir -p "$OUT_DIR"
chmod 700 "$OUT_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"; unset SUPABASE_DB_URL' EXIT

echo "Exporting custom roles..."
supabase db dump --remote="$SUPABASE_DB_URL" -f "$WORK/roles.sql" --role-only

echo "Exporting schema..."
supabase db dump --remote="$SUPABASE_DB_URL" --schema public -f "$WORK/schema.sql"

echo "Exporting public-schema application data only (Auth and managed schemas excluded)..."
supabase db dump --remote="$SUPABASE_DB_URL" --schema public -f "$WORK/data.sql" --use-copy --data-only

for f in roles.sql schema.sql data.sql; do
  [[ -s "$WORK/$f" ]] || { echo "Export missing or empty: $f" >&2; exit 1; }
done

cat > "$WORK/manifest.txt" <<EOF
SHANZ TECH encrypted Supabase backup
Created UTC: $STAMP
Project ref: herkiaykfdmkopuuajkp
PostgreSQL version observed at preparation: 17.12
Files: roles.sql, schema.sql, data.sql
The database export is explicitly limited to the user-managed public schema
(application tables, views, functions, policies, and public-schema data).
Supabase-managed schemas and their records are intentionally excluded: auth,
storage, realtime, vault, extension-managed schemas, and platform internals.
Auth users, password hashes, MFA factors, refresh tokens, and Auth audit history
are NOT included; restore/recreate Auth identities through a separately planned
Supabase Auth recovery procedure. Storage object files, Edge Function source,
Auth provider settings, API keys/secrets, Realtime configuration, and other
project settings are also NOT included.
EOF

tar -czf "$WORK/shanz-supabase-$STAMP.tar.gz" -C "$WORK" roles.sql schema.sql data.sql manifest.txt
ARCHIVE="$OUT_DIR/shanz-supabase-$STAMP.tar.gz.enc"

echo "Encrypting backup. OpenSSL will ask you to enter and confirm a strong passphrase."
openssl enc -aes-256-cbc -salt -pbkdf2 -iter 200000 -in "$WORK/shanz-supabase-$STAMP.tar.gz" -out "$ARCHIVE"
[[ -s "$ARCHIVE" ]] || { echo "Encrypted archive was not created." >&2; exit 1; }
(cd "$OUT_DIR" && sha256sum "$(basename "$ARCHIVE")" > "$(basename "$ARCHIVE").sha256")
chmod 600 "$ARCHIVE" "$ARCHIVE.sha256"

echo
echo "Encrypted backup created: $ARCHIVE"
echo "Checksum: $ARCHIVE.sha256"
echo "Plaintext temporary exports have been removed."
echo "Download/store the .enc file and checksum in private storage only."
echo "Do not commit either file to Git."
