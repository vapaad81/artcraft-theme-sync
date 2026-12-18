#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.cargo/bin:$PATH"

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HELPER="$PROJ/scripts/desktop_helper.py"

APPS=("wordcraft" "gridcraft")
DRY_RUN=0
FORCE_REBUILD=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --app)
      shift
      case "${1:-}" in
        wordcraft|gridcraft) APPS=("$1") ;;
        deckcraft)
          echo "DeckCraft is not included in ArtCraft Theme Sync." >&2
          exit 2
          ;;
        *) echo "Unknown app: ${1:-} (supported: wordcraft, gridcraft)" >&2; exit 2 ;;
      esac
      ;;
    --dry-run) DRY_RUN=1 ;;
    --force-rebuild) FORCE_REBUILD=1 ;;
    -h|--help)
      echo "Usage: $0 [--app wordcraft|gridcraft] [--dry-run] [--force-rebuild]"
      echo "Detects installed WordCraft/GridCraft versions, applies Omarchy theme sync patches, builds, and updates launchers."
      echo "Note: DeckCraft is not included and is left unchanged."
      exit 0
      ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

FAILED=0

process_app() {
  local app="$1"
  local ver appimage tag src_dir target_dir build_dir bin_path patch_file common_file patch_hash meta_file

  ver="$(python3 "$HELPER" version "$app")"
  appimage="$(python3 "$HELPER" appimage "$app")"
  if [[ -z "$ver" ]]; then
    echo "[$app] ERROR: Could not detect installed version from ~/.local/share/artcraft-launcher/installed.json" >&2
    return 1
  fi
  tag="v${ver}"
  src_dir="$PROJ/work/src/$app"
  target_dir="$PROJ/work/target/$app"
  build_dir="$PROJ/builds/${app}-${ver}"
  bin_path="$build_dir/$app"
  if [[ -f "$PROJ/patches/${app}-${ver}.patch" ]]; then
    patch_file="$PROJ/patches/${app}-${ver}.patch"
  else
    patch_file="$PROJ/patches/${app}.patch"
  fi
  common_file="$PROJ/common/omarchy_theme.rs"
  patch_hash="$(sha256sum "$common_file" "$patch_file" | sha256sum | awk '{print $1}')"
  meta_file="$build_dir/meta.json"

  echo "=== [$app] installed v${ver} (tag ${tag}) ==="

  local need_build=1
  if [[ "$FORCE_REBUILD" -eq 0 && -x "$bin_path" ]]; then
    if [[ -f "$meta_file" ]] && grep -q "\"patch_hash\": \"$patch_hash\"" "$meta_file"; then
      need_build=0
    elif [[ ! -f "$meta_file" ]]; then
      need_build=0
    fi
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[$app] [dry-run] Installed version: v${ver}, AppImage: ${appimage}"
    if [[ "$need_build" -eq 0 ]]; then
      echo "[$app] [dry-run] Matching synced binary already present at: $bin_path"
    else
      echo "[$app] [dry-run] Would fetch tag ${tag}, test patch ${patch_file}, and build to $bin_path"
    fi
    if [[ -d "$src_dir/.git" ]]; then
      local tmp_tree
      tmp_tree="$(mktemp -d)"
      if git -C "$src_dir" archive "$tag" 2>/dev/null | tar -x -C "$tmp_tree"; then
        if git -C "$tmp_tree" apply --check "$patch_file" 2>/dev/null; then
          echo "[$app] [dry-run] Patch check against ${tag}: OK"
        else
          echo "[$app] [dry-run] Patch check against ${tag}: CONFLICT" >&2
          git -C "$tmp_tree" apply --check "$patch_file" || true
          rm -rf "$tmp_tree"
          return 1
        fi
      else
        echo "[$app] [dry-run] Note: tag $tag not yet fetched locally; would fetch from GitHub."
      fi
      rm -rf "$tmp_tree"
    fi
    echo "[$app] [dry-run] Would point ~/.local/share/applications/ai.storyteller.${app}.desktop at $bin_path"
    return 0
  fi

  if [[ "$need_build" -eq 1 ]]; then
    mkdir -p "$PROJ/work/src" "$target_dir" "$build_dir"
    if [[ ! -d "$src_dir/.git" ]]; then
      echo "[$app] Cloning https://github.com/storytold/${app}.git @ ${tag}..."
      git clone --depth 1 --branch "$tag" "https://github.com/storytold/${app}.git" "$src_dir"
    else
      echo "[$app] Fetching tag ${tag}..."
      git -C "$src_dir" fetch --depth 1 origin "refs/tags/${tag}:refs/tags/${tag}"
      git -C "$src_dir" checkout --force "$tag"
      git -C "$src_dir" clean -fdx -e target
    fi

    echo "[$app] Checking patch ${patch_file} against ${tag}..."
    if ! git -C "$src_dir" apply --check "$patch_file"; then
      echo "[$app] CONFLICT: Patch ${patch_file} does not apply cleanly to upstream ${tag}." >&2
      echo "[$app] Leaving existing launcher untouched. See AGENTS.md for how to adapt the patch." >&2
      return 1
    fi

    cp "$common_file" "$src_dir/crates/ui-egui/src/omarchy_theme.rs"
    git -C "$src_dir" apply "$patch_file"

    echo "[$app] Building release binary (this may take 2-3 minutes)..."
    if ! CARGO_TARGET_DIR="$target_dir" cargo build --release --manifest-path "$src_dir/Cargo.toml" -p "$app"; then
      echo "[$app] BUILD FAILED for ${tag}. Leaving existing launcher untouched." >&2
      return 1
    fi
    cp -f "$target_dir/release/$app" "$bin_path"
    chmod +x "$bin_path"
  else
    echo "[$app] Reusing up-to-date synced binary: $bin_path"
  fi

  cat > "$meta_file" <<METAEOF
{
  "app": "$app",
  "version": "$ver",
  "tag": "$tag",
  "appimage": "$appimage",
  "binary": "$bin_path",
  "patch_hash": "$patch_hash",
  "updated_at": "$(date -Iseconds)"
}
METAEOF

  python3 "$HELPER" install-desktop "$app" "$ver" "$bin_path" "$appimage"
  echo "[$app] Launcher updated -> $bin_path"
}

for app in "${APPS[@]}"; do
  if ! process_app "$app"; then
    FAILED=1
  fi
done

if [[ "$FAILED" -ne 0 ]]; then
  echo "Completed with errors (see above). Unaffected apps remain working." >&2
  exit 1
fi
echo "Done! Run $PROJ/status.sh to inspect current launcher state."
