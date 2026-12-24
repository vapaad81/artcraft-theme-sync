# ArtCraft Theme Sync

Makes **WordCraft** and **GridCraft** follow the colors of the current [Omarchy](https://omarchy.org/) theme, using that theme's actual palette rather than only light or dark mode. Theme changes apply live, while the apps are open.

DeckCraft is not included.

This project is unofficial. It is not affiliated with or endorsed by the ArtCraft / Craft developers.

## What it does

- Reads the active Omarchy theme from `~/.local/state/omarchy/current/theme/colors.toml` (respecting `XDG_STATE_HOME`).
- Maps the Omarchy palette (`background`, `dark_background`, `darker_background`, `lighter_background`, `foreground`, `dark_foreground`, `light_foreground`, `accent`, `muted`, `blue`, and the other named colors) onto each app's interface colors, with WCAG contrast checks (at least 4.5:1 for text, 3.0:1 for icons and accents).
- **Live updates while open:** a background thread checks the theme files every 400 ms and repaints the app when the theme changes. There is no need to restart the app.
- **Interface:** the title bar, ribbon, tabs, menus, status bar and accents follow the theme.
- **Page and grid (on by default, can be switched off):** the WordCraft document page and the GridCraft worksheet grid can also use the theme colors. See [Themed page and grid](#themed-page-and-grid).
- **Graceful fallback:** if `colors.toml` is missing or invalid, or `ARTCRAFT_OMARCHY_THEME=0` is set in the environment, both apps fall back to their built-in light and dark palettes.
- **Original AppImages preserved:** the WordCraft and GridCraft AppImages installed by ArtCraft Launcher are never modified or deleted. The scripts build separate patched copies and point the apps' launchers at them.
- **Office file defaults preserved:** the updated `.desktop` entries keep unquoted `Exec=` paths and the full `MimeType=` lists, so `.docx` and `.xlsx` files keep opening in WordCraft and GridCraft.

## Themed page and grid

The page and grid theming only changes what you see on screen. Saved files, PDF exports and printed pages keep their original colors on white paper.

- **WordCraft** (switch: **View › Dark Mode › Switch Modes**, on by default):
  - The page background uses the theme `background`, default text uses the theme `foreground`, and default headings (Heading 1 to Heading 5) use the theme `accent`, adjusted for contrast.
  - Text and highlights that were given a color keep that color, adjusted only when it would be hard to read against the themed background. Pictures keep their own colors.
  - Switch it off with **View › Dark Mode › Switch Modes**. The document then shows on white paper with its original colors, while the interface stays themed. In WordCraft 0.21.0, **Switch Modes** is a button in the **Dark Mode** group of the View tab. In WordCraft 0.18.1, it is under the **Dark Mode** menu on the View tab, and there is also a **File › Options › Theme page with Omarchy colors** checkbox.
  - The choice is saved as `themedPage`, in `~/.config/wordcraft/config.toml` in WordCraft 0.21.0 and in `~/.config/wordcraft/ui.json` in WordCraft 0.18.1.
- **GridCraft** (switch: **View › Themed Grid**, on by default):
  - The grid background uses the theme `background`, default cell text uses the theme `foreground`, and gridlines adapt to stay visible.
  - Cells that were given a fill or font color keep it, adjusted only when it would be hard to read.
  - Switch it off with **View › Themed Grid** to show the white grid with the original cell colors, while the interface stays themed.
  - **File › Print** preview always shows white paper with the original colors.
  - The choice is saved in `~/.config/gridcraft/ui.json` (`themedGrid`).

Each app remembers its own switch. If you switch it off, it stays off for the next document you open until you switch it back on.

## Screenshots

| | |
| --- | --- |
| ![WordCraft with the themed page on, Tokyo Night](screenshots/wordcraft-themed-on-tokyo-night.png) | ![WordCraft with the themed page off, Tokyo Night](screenshots/wordcraft-themed-off-tokyo-night.png) |
| WordCraft, themed page **on** (Tokyo Night) | WordCraft, themed page **off**: original white page, themed interface |
| ![WordCraft with the themed page on, Jade Horse](screenshots/wordcraft-themed-on-jade-horse.png) | ![WordCraft with the themed page off, Jade Horse](screenshots/wordcraft-themed-off-jade-horse.png) |
| WordCraft, themed page **on** (Jade Horse) | WordCraft, themed page **off**: original white page, themed interface |
| ![WordCraft with the themed page on, Catppuccin Latte](screenshots/wordcraft-themed-on-latte.png) | ![GridCraft with the themed grid on, Catppuccin Latte](screenshots/gridcraft-themed-on-latte.png) |
| WordCraft, themed page **on** (Catppuccin Latte, light theme) | GridCraft, themed grid **on** (Catppuccin Latte) |
| ![GridCraft with the themed grid on, Tokyo Night](screenshots/gridcraft-themed-on-tokyo-night.png) | ![GridCraft with the themed grid off, Tokyo Night](screenshots/gridcraft-themed-off-tokyo-night.png) |
| GridCraft, themed grid **on** (Tokyo Night) | GridCraft, themed grid **off**: original white grid, themed interface |
| ![GridCraft with the themed grid on, Jade Horse](screenshots/gridcraft-themed-on-jade-horse.png) | ![GridCraft with the themed grid off, Jade Horse](screenshots/gridcraft-themed-off-jade-horse.png) |
| GridCraft, themed grid **on** (Jade Horse) | GridCraft, themed grid **off**: original white grid, themed interface |
| ![GridCraft print preview on white paper](screenshots/gridcraft-print-preview.png) | |
| GridCraft print preview stays on white paper | |

These screenshots were retaken with WordCraft 0.21.0 and GridCraft 0.20.0. The GridCraft print preview shot is from 0.19.1; the print path is unchanged between versions.

## Requirements

- Omarchy (Linux, x86_64), which provides the theme files.
- WordCraft and GridCraft installed with **ArtCraft Launcher**. The scripts find the installed versions in `~/.local/share/artcraft-launcher/installed.json`.
- To build from source: `git`, `python3`, and Rust (`cargo` and `rustc`) **1.95 or newer**, plus a C linker (`cc`, from `base-devel` on Arch/Omarchy). The first build downloads the apps' Rust dependencies and can take several minutes and several GB of disk space.

### Supported versions

Supported versions: **WordCraft 0.22.0, 0.21.0 and 0.18.1**, **GridCraft 0.20.0 and 0.19.1**.

`reapply.sh` picks the patch for the installed version (`patches/<app>-<version>.patch`) and uses `patches/<app>.patch` for any other version.

The saved patches target specific upstream versions. A newer release may move the theme code, and then `reapply.sh` reports `CONFLICT` for that app, leaves its current launcher working, and stops. [AGENTS.md](AGENTS.md) explains how to adapt a patch.

## Install

```bash
git clone https://github.com/vapaad81/artcraft-theme-sync.git
cd artcraft-theme-sync
./reapply.sh --dry-run   # shows the installed versions and checks the patches, changes nothing
./reapply.sh            # builds the patched apps and updates their launchers
./status.sh             # shows which versions are installed and whether the launchers are synced
```

Then start WordCraft and GridCraft from their normal launchers or by opening a `.docx` or `.xlsx` file. If an app was already open, close it and open it again to load the patched build.

Keep this folder where it is after installing: the launchers point at the patched builds inside `builds/`.

## After updating WordCraft or GridCraft

An update from ArtCraft Launcher puts the original launcher back, so run the setup again from this folder:

```bash
git pull
./reapply.sh
```

Other commands:

```bash
./reapply.sh --dry-run                      # check without changing anything
./reapply.sh --app wordcraft                # one app only
./reapply.sh --app gridcraft --force-rebuild
./status.sh                                 # installed versions, launcher state, default apps for Office files
```

## Uninstall

```bash
./restore.sh                      # both apps back to their original AppImage launchers
./restore.sh --app wordcraft      # one app only
```

## Repository layout

- `common/omarchy_theme.rs`: Omarchy `colors.toml` parser, live watcher and contrast utilities, shared by both apps. No extra crate dependencies.
- `patches/wordcraft-0.22.0.patch`, `patches/wordcraft-0.21.0.patch`, `patches/wordcraft-0.18.1.patch`, `patches/gridcraft-0.20.0.patch`, `patches/gridcraft-0.19.1.patch`: the changes applied to each supported upstream version.
- `patches/wordcraft.patch`, `patches/gridcraft.patch`: fallback patches, the same as the latest supported versions, used for other versions.
- `reapply.sh`, `status.sh`, `restore.sh`, `scripts/desktop_helper.py`: setup, status and restore scripts.
- `scripts/verify_screenshots.py`: optional visual check. It opens both apps, switches the Omarchy theme to test live switching, saves screenshots in `screenshots/`, and restores the original theme. It overwrites screenshots in that folder.
- `work/`, `builds/`, `backups/`: created locally and ignored by git. They hold source checkouts, build caches, patched binaries and launcher backups.

## Contributors

Built with AI assistants working under Garrett Peebles's direction:

- **Grokbot** — implemented the original theme sync on gpx-zen: the shared Omarchy palette parser and live watcher, the WordCraft and GridCraft patches, and the `reapply.sh` / `status.sh` / `restore.sh` tooling.
- **Qwen4** — audited and verified that work on GPX-Archinstein, updated the documentation, recaptured the showcase screenshots on the supported builds, published this repository, and filed the upstream feature requests ([storytold/wordcraft#11432](https://github.com/storytold/wordcraft/issues/11432), [storytold/gridcraft#5636](https://github.com/storytold/gridcraft/issues/5636)).

## License and attribution

The scripts, patches and shared theme code in this repository are released under the [MIT License](LICENSE), Copyright (c) 2026 Garrett Peebles.

WordCraft and GridCraft are separate projects by the ArtCraft Team and their contributors, licensed under MIT OR Apache-2.0:

- [storytold/wordcraft](https://github.com/storytold/wordcraft): Copyright (c) 2026 ArtCraft Team and the WordCraft contributors
- [storytold/gridcraft](https://github.com/storytold/gridcraft): Copyright (c) 2026 ArtCraft Team and the GridCraft contributors

This repository does not include their source code. `reapply.sh` downloads the matching upstream release tag, applies the patches here, and builds it. The resulting patched builds are modified copies of WordCraft and GridCraft and remain under the upstream license, MIT OR Apache-2.0. Each upstream repository includes `LICENSE-MIT`, `LICENSE-APACHE` and `NOTICE`.
