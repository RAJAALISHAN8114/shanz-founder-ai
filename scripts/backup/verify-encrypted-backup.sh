#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

for cmd in openssl tar sha256sum; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Missing required command: $cmd" >&2; exit 1; }
done

ARCHIVE="${1:-}"
[[ -n "$ARCHIVE" && -f "$ARCHIVE" ]] || { echo "Usage: $0 path/to/backup.tar.gz.enc" >&2; exit 1; }
[[ -f "$ARCHIVE.sha256" ]] || { echo "Checksum file is missing: $ARCHIVE.sha256" >&2; exit 1; }

echo "Checking encrypted archive checksum..."
ARCHIVE_DIR="$(cd "$(dirname "$ARCHIVE")" && pwd)"
ARCHIVE_BASE="$(basename "$ARCHIVE")"
(cd "$ARCHIVE_DIR" && sha256sum -c "$ARCHIVE_BASE.sha256")

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "Decrypting to a temporary private directory. OpenSSL will ask for the passphrase."
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in "$ARCHIVE" -out "$WORK/backup.tar.gz"
tar -tzf "$WORK/backup.tar.gz" >/dev/null
tar -xzf "$WORK/backup.tar.gz" -C "$WORK"

for f in roles.sql schema.sql data.sql manifest.txt; do
  [[ -s "$WORK/$f" ]] || { echo "Backup archive is incomplete: $f" >&2; exit 1; }
done

echo "PASS: encrypted file integrity, decryption, archive, and required dump files verified."
echo "This does NOT prove the SQL can be restored. Restore only into an isolated test database."
