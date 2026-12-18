#!/usr/bin/env python3
"""Helper to inspect, update, and restore ArtCraft desktop entries safely."""
import json
import pathlib
import shutil
import subprocess
import sys
from datetime import datetime

HOME = pathlib.Path.home()
PROJ = pathlib.Path(__file__).resolve().parent.parent
INSTALLED_JSON = HOME / ".local/share/artcraft-launcher/installed.json"
APPS_DIR = HOME / ".local/share/applications"
ORIG_BACKUP_DIR = PROJ / "backups/original-desktop"

APP_META = {
    "wordcraft": {
        "name": "WordCraft",
        "comment": "Writing and document design",
        "categories": "Office;WordProcessor;",
        "desktop": "ai.storyteller.wordcraft.desktop",
        "icon": "ai.storyteller.wordcraft",
        "wmclass": "ai.storyteller.wordcraft",
        "mime": (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document;"
            "application/vnd.ms-word.document.macroEnabled.12;"
            "application/vnd.openxmlformats-officedocument.wordprocessingml.template;"
            "application/vnd.ms-word.template.macroEnabled.12;"
            "application/msword;application/msword-template;"
            "application/vnd.oasis.opendocument.text;application/rtf;text/rtf;"
        ),
        "test_mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    },
    "gridcraft": {
        "name": "GridCraft",
        "comment": "Spreadsheets and data",
        "categories": "Office;Spreadsheet;",
        "desktop": "ai.storyteller.gridcraft.desktop",
        "icon": "ai.storyteller.gridcraft",
        "wmclass": "ai.storyteller.gridcraft",
        "mime": (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;"
            "application/vnd.ms-excel.sheet.macroEnabled.12;"
            "application/vnd.ms-excel.sheet.binary.macroEnabled.12;"
            "application/vnd.oasis.opendocument.spreadsheet;"
            "text/csv;text/tab-separated-values;"
        ),
        "test_mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    },
}

def load_installed():
    if not INSTALLED_JSON.exists():
        return {}
    data = json.loads(INSTALLED_JSON.read_text())
    return data.get("apps", {})

def parse_desktop(path: pathlib.Path):
    out = {}
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        if "=" in line and not line.startswith("#") and not line.startswith("["):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out

def backup_desktop(app: str):
    meta = APP_META[app]
    desktop_path = APPS_DIR / meta["desktop"]
    if not desktop_path.exists():
        return
    ORIG_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    orig_copy = ORIG_BACKUP_DIR / meta["desktop"]
    parsed = parse_desktop(desktop_path)
    if not orig_copy.exists() and "X-ArtCraft-Theme-Sync-Version" not in parsed:
        shutil.copy2(desktop_path, orig_copy)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    snap_dir = PROJ / "backups" / f"desktop-{ts}"
    snap_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(desktop_path, snap_dir / meta["desktop"])

def write_synced_desktop(app: str, version: str, binary_path: str, appimage_path: str):
    meta = APP_META[app]
    backup_desktop(app)
    desktop_path = APPS_DIR / meta["desktop"]
    existing_mime = parse_desktop(desktop_path).get("MimeType") or parse_desktop(ORIG_BACKUP_DIR / meta["desktop"]).get("MimeType") or meta["mime"]
    content = "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        f"Name={meta['name']}",
        f"Comment={meta['comment']}",
        f"Exec={binary_path} %F",
        f"Icon={meta['icon']}",
        "Terminal=false",
        f"Categories={meta['categories']}",
        f"StartupWMClass={meta['wmclass']}",
        f"MimeType={existing_mime}",
        "X-ArtCraft-Launcher=true",
        f"X-ArtCraft-Theme-Sync-Version={version}",
        f"X-ArtCraft-Theme-Sync-AppImage={appimage_path}",
        "",
    ])
    desktop_path.write_text(content)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(APPS_DIR)], check=False)

def restore_desktop(app: str):
    meta = APP_META[app]
    installed = load_installed()
    info = installed.get(app, {})
    appimage = info.get("path", "")
    desktop_path = APPS_DIR / meta["desktop"]
    backup_desktop(app)
    if appimage and pathlib.Path(appimage).exists():
        content = "\n".join([
            "[Desktop Entry]",
            "Type=Application",
            f"Name={meta['name']}",
            f"Comment={meta['comment']}",
            f"Exec={appimage} %F",
            f"Icon={meta['icon']}",
            "Terminal=false",
            f"Categories={meta['categories']}",
            f"StartupWMClass={meta['wmclass']}",
            f"MimeType={meta['mime']}",
            "X-ArtCraft-Launcher=true",
            "",
        ])
        desktop_path.write_text(content)
    else:
        orig_copy = ORIG_BACKUP_DIR / meta["desktop"]
        if orig_copy.exists():
            shutil.copy2(orig_copy, desktop_path)
        else:
            raise SystemExit(f"Cannot restore {app}: neither AppImage nor original backup found.")
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(APPS_DIR)], check=False)
    print(f"Restored {app} launcher -> {appimage or 'saved original backup'}")

def show_status():
    installed = load_installed()
    omarchy_dir = HOME / ".local/state/omarchy/current"
    theme_name = (omarchy_dir / "theme.name").read_text().strip() if (omarchy_dir / "theme.name").exists() else "(unknown)"
    mode = "(unknown)"
    colors_toml = omarchy_dir / "theme/colors.toml"
    if colors_toml.exists():
        for line in colors_toml.read_text().splitlines():
            if line.strip().startswith("mode"):
                mode = line.split("=", 1)[1].strip().strip('"').strip("'")
                break
    print(f"Omarchy theme: {theme_name} (mode={mode})")
    print()
    for app in ("wordcraft", "gridcraft"):
        meta = APP_META[app]
        info = installed.get(app, {})
        inst_ver = info.get("version", "(not in installed.json)")
        inst_path = info.get("path", "(unknown)")
        desktop_path = APPS_DIR / meta["desktop"]
        d = parse_desktop(desktop_path)
        exec_line = d.get("Exec", "(missing)")
        sync_ver = d.get("X-ArtCraft-Theme-Sync-Version")
        if sync_ver:
            if sync_ver == inst_ver:
                state = f"SYNCED (modified v{sync_ver}, matches installed)"
            else:
                state = f"OUTDATED (synced v{sync_ver}, installed v{inst_ver} -> run ./reapply.sh)"
        else:
            state = f"ORIGINAL / UNSYNCED (installed v{inst_ver} -> run ./reapply.sh)"
        mime_default = "(xdg-mime unavailable)"
        if shutil.which("xdg-mime"):
            r = subprocess.run(["xdg-mime", "query", "default", meta["test_mime"]], capture_output=True, text=True)
            mime_default = r.stdout.strip() or "(none)"
        print(f"{meta['name']}:")
        print(f"  Status:          {state}")
        print(f"  Installed:       v{inst_ver} ({inst_path})")
        print(f"  Launcher Exec:   {exec_line}")
        print(f"  Default handler: {mime_default}")
        print()
    print("DeckCraft:")
    print("  Status:          NOT INCLUDED (ArtCraft Theme Sync does not change DeckCraft)")

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        show_status()
    elif cmd == "version":
        info = load_installed().get(sys.argv[2], {})
        print(info.get("version", ""))
    elif cmd == "appimage":
        info = load_installed().get(sys.argv[2], {})
        print(info.get("path", ""))
    elif cmd == "install-desktop":
        write_synced_desktop(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif cmd == "restore":
        restore_desktop(sys.argv[2])
    else:
        raise SystemExit(f"Unknown command: {cmd}")

if __name__ == "__main__":
    main()
