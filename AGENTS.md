# AGENTS.md — ArtCraft Theme Sync Maintenance Guide

This file gives future agents everything needed to reapply, update, debug, or restore Omarchy theme sync for **WordCraft** and **GridCraft**. Run the commands below from the root of this repository.

## Scope & Guardrails

- **Managed apps:** `wordcraft` and `gridcraft` ONLY.
- **Not included:** `deckcraft`. Do not patch, build, or alter DeckCraft's launcher or desktop entry.
- **Do not silently upgrade apps:** always build the exact upstream tag `v<version>` matching `~/.local/share/artcraft-launcher/installed.json`.
- **Keep original AppImages untouched:** never overwrite or delete files in `~/Applications/`.
- **Preserve Office file associations:** `~/.local/share/applications/ai.storyteller.{wordcraft,gridcraft}.desktop` MUST have an **unquoted** `Exec=<path> %F` line and the full `MimeType=` line. Quoted `Exec=` paths break `xdg-mime`/`xdg-open` and cause fallback to LibreOffice.
- **No secrets** or personal paths in repo files or logs.

## Routine Reapply After an ArtCraft Update

After WordCraft or GridCraft is updated with ArtCraft Launcher:

1. Check current state:
   ```bash
   ./status.sh
   ```
2. Dry-run to see if the saved patch applies cleanly to the new version:
   ```bash
   ./reapply.sh --dry-run
   ```
3. Run the reapply:
   ```bash
   ./reapply.sh
   ```
   If an app has a patch conflict or build failure, `reapply.sh` stops for that app without touching its existing working launcher.

## Architecture & Files Changed

Both apps centralize all UI chrome colors in `crates/ui-egui/src/theme.rs` (`Tokens`) and have zero new crate dependencies added:

1. **`common/omarchy_theme.rs`** (copied to `crates/ui-egui/src/omarchy_theme.rs` in each app):
   - Parses `~/.local/state/omarchy/current/theme/colors.toml` (`mode`, `background`, `dark_background`, `darker_background`, `lighter_background`, `foreground`, `dark_foreground`, `light_foreground`, `bright_foreground`, `accent`, `selection`, `muted`, named ANSI colors).
   - Polls `theme.generation` + `colors.toml` by path every 400 ms on one background thread (`omarchy-theme-watch`) so Omarchy's atomic `theme/` directory swap never invalidates the watch.
   - Disabled automatically under `#[cfg(test)]` or when `ARTCRAFT_OMARCHY_THEME=0`.
2. **WordCraft (`patches/wordcraft.patch`)**:
   - `crates/ui-egui/src/lib.rs`: `pub mod omarchy_theme;`
   - `crates/ui-egui/src/app/prefs.rs`: starts `omarchy_theme::start_watcher` in `watch_desktop_theme` and lets Omarchy `mode_dark` inform `ui_is_dark()`.
   - `crates/ui-egui/src/app.rs`: checks `omarchy_theme::revision()` via `ctx.data` (`egui::Id::NULL.with("artcraft_omarchy_rev")`) and reapplies `theme::apply(ctx, effective)` on change.
   - `crates/ui-egui/src/theme.rs`: `Tokens::for_dark`, `Tokens::from_omarchy`, `Tokens::get`, and `apply` use Omarchy chrome tokens when `p.mode_dark == dark` while keeping document page/content/semantic defaults from `Tokens::dark()`/`Tokens::light()`.
   - *Note for future versions (e.g. v0.21.0+):* upstream moved/split `theme.rs` into `crates/ui-egui/src/theme/legacy.rs` in newer releases. If `patches/wordcraft.patch` conflicts on `theme.rs`, inspect `crates/ui-egui/src/theme/` for where `Tokens` and `apply` live.
3. **GridCraft (`patches/gridcraft.patch`)**:
   - `crates/ui-egui/src/lib.rs`: `pub mod omarchy_theme;`
   - `crates/ui-egui/src/app/prefs.rs`: lets Omarchy `mode_dark` inform `sync_theme_preference` when `self.ui.system_theme` is true.
   - `crates/ui-egui/src/app.rs`: starts `omarchy_theme::start_watcher` and checks `omarchy_theme::revision()` to call `theme::apply_visuals(ctx)` on change.
   - `crates/ui-egui/src/theme.rs`: `Tokens::for_dark`, `Tokens::from_omarchy`, `Tokens::get`, and `apply_visuals` override UI chrome tokens while keeping all white-sheet tokens (`grid_bg`, `cell_text`, `gridline`, `sheet_*`) and semantic colors intact.

## Handling Patch Conflicts After an Upstream Update

If `reapply.sh` reports `CONFLICT` for an app at new version `vX.Y.Z`:

1. Check out the new tag in `work/src/<app>`:
   ```bash
   cd ./work/src/<app>
   git fetch --depth 1 origin refs/tags/vX.Y.Z:refs/tags/vX.Y.Z
   git checkout --force vX.Y.Z
   git clean -fdx -e target
   ```
2. Inspect the conflicting hunks (`git apply --reject ../../../patches/<app>.patch` or locate `Tokens` and `apply` in `crates/ui-egui/src/`).
3. Copy `common/omarchy_theme.rs` into `crates/ui-egui/src/omarchy_theme.rs` and re-apply the 4 small wiring points (`lib.rs`, `theme*`, `app.rs`, `app/prefs.rs`).
4. Remove any `.rej` files and regenerate the patch (keeping `omarchy_theme.rs` untracked so the patch only tracks edits to upstream files):
   ```bash
   git diff > ../../../patches/<app>.patch
   ```
5. Run `./reapply.sh --app <app> --force-rebuild`.
6. Verify visually (see Testing below), then commit the updated patch in this repository.

## Testing

Run the built-in control-socket screenshot verifier (captures rendered egui frames directly, even if the screen is locked, tests live dark -> light -> dark switching, and restores the original Omarchy theme automatically):

```bash
python3 ./scripts/verify_screenshots.py
```

Check the resulting PNGs in `screenshots/`:
- UI chrome (title bar, ribbon, tabs, status bar, accent) matches the Omarchy theme in both dark and light modes.
- With the themed page and grid on (the default), the WordCraft page and the GridCraft grid use the theme background and foreground. With them switched off, they are white with the original content colors.
- GridCraft's print preview stays on white paper.
- Live switch from dark -> light -> dark completes without restarting either app.

## Restore

To return launchers to the original AppImages:
```bash
./restore.sh
```

### Content Theming Architecture (Display-Only)

- **WordCraft (`patches/wordcraft.patch`):**
  - `crates/render/src/lib.rs`: adds `ThemePage { bg, fg, accent, dark }` and `RenderOptions::theme_page` (default `None`). When `Some`, `paper_of`, `blank_paper`, `ink`, `ink_bg`, and `ink_text` map white paper -> `bg`, black/default text -> `fg`, built-in `HEADING_BLUE` (`#0F4761`) -> contrast-ensured `accent`, and keep explicit colors unless WCAG contrast < 4.5:1. Pictures and color glyphs are untouched. PDF export and printing use default `RenderOptions` (`theme_page: None`).
  - `crates/ui-egui/src/canvas/pages.rs`: `omarchy_theme_page()`, sets `opts.theme_page` when `opts.dark` is true, and hashes `omarchy_theme::revision()` into `view_key` so live theme switches re-render cached page tiles.
  - `crates/ui-egui/src/previews.rs` & `objects.rs`: applies `omarchy_theme_page()` to style gallery snippets and object drag previews; includes `omarchy_theme::revision()` in style cache keys.
  - `crates/ui-egui/src/lib.rs` & `app/prefs.rs`: adds `UiState::themed_page: Option<bool>` (`themedPage` in `ui.json`). When Omarchy sync is active, `None` defaults to `true` (so existing configs with `darkPage: false` start themed ON), and user toggles persist as `Some(bool)`. Under `#[cfg(test)]` or `ARTCRAFT_OMARCHY_THEME=0`, falls back to original `dark_page` behavior.
  - `crates/ui-egui/src/ribbon/view.rs` & `options.rs`: `View › Switch Modes` reflects active toggle state (`v.dark_mode`).
- **GridCraft (`patches/gridcraft.patch`):**
  - `crates/ui-egui/src/lib.rs`: adds `UiPrefs::themed_grid: bool` (`themedGrid` in `ui.json`, default `true`).
  - `crates/ui-egui/src/theme.rs`: adds `GridPalette { bg, fg, gridline, themed }` and `Tokens::grid_palette(themed_grid)` while keeping `Tokens::grid_bg = WHITE` and `cell_text = BLACK` so print preview, thumbnails, and galleries stay white.
  - `crates/ui-egui/src/grid/{show,quadrant,cell_paint,editor}.rs` & `paper_view.rs`: paints grid background, gridlines, default text, default borders, overflow masks, and in-cell editor using `GridPalette` with WCAG contrast checks for explicit colors.
  - `crates/ui-egui/src/backstage/print.rs`: explicitly paints print preview paper with `egui::Color32::WHITE`.
  - `crates/ui-egui/src/ribbon/view.rs`, `app/commands.rs`, `control.rs`: adds **View › Themed Grid** checkbox and `view.themedGrid` command (leaving title-bar Dark Mode untouched).

## Version-Specific Patches

`reapply.sh` uses `patches/<app>-<version>.patch` when it exists and falls back to `patches/<app>.patch`:

- `patches/wordcraft-0.18.1.patch`: WordCraft 0.18.1 (theme code in `theme.rs`, settings in `~/.config/wordcraft/ui.json`).
- `patches/wordcraft-0.21.0.patch`: WordCraft 0.21.0 (theme code also in `theme/legacy.rs`; settings, including `themedPage`, in `~/.config/wordcraft/config.toml`; **Switch Modes** is shown directly in the View tab's **Dark Mode** group).
- `patches/wordcraft-0.22.0.patch`: WordCraft 0.22.0 (updated context for `root_env`, canvas imports, and the module list). The same patch is stored as `patches/wordcraft.patch`.
- `patches/gridcraft-0.19.1.patch`: GridCraft 0.19.1.
- `patches/gridcraft-0.20.0.patch`: GridCraft 0.20.0 (small context changes in `app.rs`, `lib.rs` and `theme.rs`). The same patch is stored as `patches/gridcraft.patch`.

When adapting to a newer version, save the result as `patches/<app>-<version>.patch` so the older versions keep working.

`scripts/desktop_helper.py` keeps the existing `MimeType=` line of the installed `.desktop` entry, so file types added by newer versions (such as WordCraft 0.21.0's `text/markdown`, `text/x-tex` and `text/html`) stay associated, and writes unquoted `Exec=` paths.

`reapply.sh` adds `~/.cargo/bin` to `PATH` so a Rust installed with rustup is found.

## Control-socket & screenshot gotchas (learned 2026-12-18)

- **Control ports & credentials:** WordCraft runs with `--control 17981` (key at `~/.config/wordcraft/control-key.local-17981`), GridCraft with `--control 17979` (token at `/run/user/$UID/gridcraft/control-17979.token`). Delete stale key/token files before relaunching; key files are written in stages, so wait until the content stops changing before authenticating.
- **Auth schema:** the supported builds accept `{"method": "auth", "params": {"token": <key>}}` for both apps. Scripts using a top-level `"key"` field get `authentication required` from WordCraft 0.21.0; `scripts/verify_screenshots.py` was fixed for this on 2026-12-18.
- **Theme switching:** `omarchy theme set "<Display Name>"` (e.g. `"Tokyo Night"`, `"Jade Horse"`, `"Catppuccin Latte"`). `omarchy theme list` shows more themes than exist under `/usr/share/omarchy/themes` (e.g. `Lotr`, `Firmitas Utilitas Venustas`, the `* V2` set); `~/.local/state/omarchy/current/theme.name` holds the slug.
- **Showcase screenshots:** `scripts/retake_theme_shots.py <0|1|2|restore>` recaptures on/off pairs for Tokyo Night, Jade Horse and Catppuccin Latte on the installed synced builds. It needs `builds/` from `reapply.sh` (symlink it from the working repo when running from a publish copy). Under headless `wayland-1` windows can open at odd portrait sizes; the script crops every shot to the 1410:850 aspect. The round "WU" badge in WordCraft title bars is the built-in author placeholder's initials ("WordCraft User", config key `author`) — not personal data.
- **Upstream tracking:** filed 2026-12-18: storytold/wordcraft#11432 and storytold/gridcraft#5636 (both link to this repo). Related open upstream: wordcraft#1722 + PR #2474, gridcraft#1264 + PRs #3431/#3082, storytold/artcraft#2038. Check with `gh issue view 11432 -R storytold/wordcraft`. If any of these merge and change theme behaviour, re-run `reapply.sh --dry-run`, rebuild, and re-verify with `scripts/verify_screenshots.py`; if none merge, `reapply.sh` after each ArtCraft update remains the permanent path.
