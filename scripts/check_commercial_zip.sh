#!/usr/bin/env bash
set -euo pipefail
archive="${1:-}"
if [[ -z "$archive" || ! -f "$archive" ]]; then
  echo "usage: scripts/check_commercial_zip.sh path/to/commercial.zip" >&2
  exit 2
fi
command -v unzip >/dev/null
command -v grep >/dev/null
matches=0
while IFS= read -r entry; do
  [[ -z "$entry" ]] && continue
  if unzip -p "$archive" "$entry" 2>/dev/null | grep -aEin 'open-meteo|customer-api|api\.open-meteo'; then
    echo "FORBIDDEN_REFERENCE: $entry" >&2
    matches=1
  fi
done < <(unzip -Z1 "$archive")
if [[ "$matches" -ne 0 ]]; then
  echo "COMMERCIAL_ZIP_REJECTED" >&2
  exit 1
fi
echo "COMMERCIAL_ZIP_GREP_PASS"
