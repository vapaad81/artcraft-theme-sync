#!/usr/bin/env bash
set -euo pipefail
PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HELPER="$PROJ/scripts/desktop_helper.py"
APPS=("wordcraft" "gridcraft")
while [[ $# -gt 0 ]]; do
  case "$1" in
    --app)
      shift
      case "${1:-}" in
        wordcraft|gridcraft) APPS=("$1") ;;
        *) echo "Unknown app: ${1:-} (supported: wordcraft, gridcraft)" >&2; exit 2 ;;
      esac
      ;;
    -h|--help)
      echo "Usage: $0 [--app wordcraft|gridcraft]"
      echo "Restores WordCraft and/or GridCraft desktop launchers to their original AppImages."
      exit 0
      ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done
for app in "${APPS[@]}"; do
  python3 "$HELPER" restore "$app"
done
