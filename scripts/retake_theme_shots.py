"""Retake the showcase screenshots on the currently installed synced builds.

Launches the patched binaries with their control sockets, switches the Omarchy
theme live, flips each app's themed-content switch, and captures rendered frames
via the control socket. Restores the original theme and WordCraft config at the end.

Usage:
  python3 -u scripts/retake_theme_shots.py 0        # one theme (Tokyo Night)
  python3 -u scripts/retake_theme_shots.py 1        # one theme (Jade Horse)
  python3 -u scripts/retake_theme_shots.py 2        # one theme (Catppuccin Latte)
  python3 -u scripts/retake_theme_shots.py restore  # theme + config back, pixel report
"""

import json, os, pathlib, re, socket, subprocess, sys, time

HOME = pathlib.Path.home()
PROJ = pathlib.Path(__file__).resolve().parent.parent
SHOTS = PROJ / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
RUNTIME = pathlib.Path(f"/run/user/{os.getuid()}")
INSTALLED_JSON = HOME / ".local/share/artcraft-launcher/installed.json"
STATE = pathlib.Path("/tmp/opencode/retake-state.json")

env = os.environ.copy()
env["XDG_RUNTIME_DIR"] = str(RUNTIME)
env["WAYLAND_DISPLAY"] = "wayland-1"

# (omarchy theme display name, filename slug, take an "off" shot too)
THEMES = [
    ("Tokyo Night", "tokyo-night", True),
    ("Jade Horse", "jade-horse", True),
    ("Catppuccin Latte", "latte", False),
]

WC_PORT = 17981
GC_PORT = 17979
wc_key_path = HOME / ".config/wordcraft" / f"control-key.local-{WC_PORT}"
gc_tok_path = RUNTIME / "gridcraft" / f"control-{GC_PORT}.token"
wc_cfg = HOME / ".config/wordcraft/config.toml"


def wait_stable_file(path: pathlib.Path, timeout=20.0):
    """Read a control key/token once its content has stopped changing."""
    last, t0 = None, time.time()
    while time.time() - t0 < timeout:
        if path.exists():
            c = path.read_text().strip()
            if c and c == last:
                return c
            last = c
        time.sleep(0.3)
    raise RuntimeError(f"Timed out waiting for {path}")


class CtrlClient:
    def __init__(self, port: int):
        for attempt in range(10):
            try:
                self.sock = socket.create_connection(("127.0.0.1", port), timeout=15.0)
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError(f"control port {port} never came up")
        self.f = self.sock.makefile("rwb", buffering=0)
        self.buf = b""

    def send(self, obj: dict):
        line = (json.dumps(obj) + "\n").encode()
        self.sock.sendall(line)
        while b"\n" not in self.buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("EOF on control socket")
            self.buf += chunk
        raw, self.buf = self.buf.split(b"\n", 1)
        return json.loads(raw.decode())

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def synced_binary(app: str) -> pathlib.Path:
    info = json.loads(INSTALLED_JSON.read_text()).get("apps", {}).get(app, {})
    ver = info.get("version", "")
    path = PROJ / "builds" / f"{app}-{ver}" / app
    if not ver or not path.exists():
        raise SystemExit(f"No synced {app} binary at {path}; run ./reapply.sh first.")
    return path


def set_wc_themed_page(on: bool):
    t = wc_cfg.read_text()
    val = "true" if on else "false"
    if re.search(r"^themedPage\s*=", t, re.M):
        t = re.sub(r"^themedPage\s*=.*$", f"themedPage = {val}", t, flags=re.M)
    else:
        t = t.rstrip("\n") + f"\nthemedPage = {val}\n"
    wc_cfg.write_text(t)


def stop(proc, client):
    if client:
        client.close()
    if proc:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()


def shot(client, path: pathlib.Path):
    client.send({"id": 99, "method": "ui.screenshot", "params": {"path": str(path)}})
    time.sleep(0.4)
    print(f"  shot {path.name}", flush=True)


def theme_now():
    return (HOME / ".local/state/omarchy/current/theme.name").read_text().strip()


def save_state():
    STATE.write_text(json.dumps({"orig_theme": theme_now(), "wc_cfg": wc_cfg.read_text()}))


def kill_leftovers():
    for pat in (rf"wordcraft-0[^\n]*--control {WC_PORT}", rf"gridcraft-0[^\n]*--control {GC_PORT}"):
        subprocess.run(["pkill", "-f", pat], stderr=subprocess.DEVNULL)
    time.sleep(0.5)


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "0"
    if arg == "restore":
        st = json.loads(STATE.read_text())
        subprocess.run(["omarchy", "theme", "set", st["orig_theme"]],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wc_cfg.write_text(st["wc_cfg"])
        print(f"theme restored to {st['orig_theme']}; wordcraft config restored", flush=True)
        from PIL import Image

        def lum(im, fx0, fx1, fy0, fy1):
            W, H = im.size
            px = [im.getpixel((x, y)) for y in range(int(fy0 * H), int(fy1 * H), 3)
                  for x in range(int(fx0 * W), int(fx1 * W), 3)]
            return sum((r + g + b) / 3 for r, g, b in px) / len(px)

        for _, slug, take_off in THEMES:
            for app in ("wordcraft", "gridcraft"):
                for tag in (["on", "off"] if take_off else ["on"]):
                    p = SHOTS / f"{app}-themed-{tag}-{slug}.png"
                    if p.exists():
                        im = Image.open(p).convert("RGB")
                        pg = lum(im, .28, .70, .55, .94)
                        print(f"{p.name:40s} chrome={lum(im, .20, .50, .10, .15):6.1f} page={pg:6.1f}"
                              f" -> page {'WHITE' if pg > 140 else 'themed'}", flush=True)
        return

    idx = int(arg)
    display, slug, take_off = THEMES[idx]
    if not STATE.exists():
        save_state()
    print(f"== theme: {display}", flush=True)
    kill_leftovers()
    subprocess.run(["omarchy", "theme", "set", display], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2.0)

    wc_bin = synced_binary("wordcraft")
    gc_bin = synced_binary("gridcraft")
    wc_key_path.unlink(missing_ok=True)
    gc_tok_path.unlink(missing_ok=True)

    gc_proc = gc_cli = None
    try:
        # GridCraft: live theme + live toggle
        gc_proc = subprocess.Popen([str(gc_bin), "--control", str(GC_PORT)],
                                   env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        gc_tok = wait_stable_file(gc_tok_path)
        gc_cli = CtrlClient(GC_PORT)
        r = gc_cli.send({"id": 0, "method": "auth", "params": {"token": gc_tok}})
        print("GC auth:", r, flush=True)
        if not r.get("ok"):
            raise RuntimeError(f"GC auth failed: {r}")
        for cell, val in [("A1", "Item"), ("B1", "Qty"), ("C1", "Price"), ("D1", "Total"),
                          ("A2", "Widgets"), ("B2", "12"), ("C2", "9.5"), ("D2", "=B2*9.5"),
                          ("A3", "Alerts"), ("B3", "-4")]:
            gc_cli.send({"id": 10, "method": "engine.execute",
                         "params": {"command": "cell.set", "params": {"cell": cell, "input": val}}})
        gc_cli.send({"id": 90, "method": "ui.key", "params": {"key": "Escape"}})
        time.sleep(1.5)
        gc_cli.send({"id": 11, "method": "engine.execute",
                     "params": {"command": "view.themedGrid", "params": {"on": True}}})
        time.sleep(1.0)
        shot(gc_cli, SHOTS / f"gridcraft-themed-on-{slug}.png")
        if take_off:
            gc_cli.send({"id": 12, "method": "engine.execute",
                         "params": {"command": "view.themedGrid", "params": {"on": False}}})
            time.sleep(1.0)
            shot(gc_cli, SHOTS / f"gridcraft-themed-off-{slug}.png")

        # WordCraft: themedPage is a startup setting, so relaunch per state
        for on, tag in [(True, "on")] + ([(False, "off")] if take_off else []):
            set_wc_themed_page(on)
            wc_key_path.unlink(missing_ok=True)
            wc_proc = None
            wc_cli = None
            try:
                wc_proc = subprocess.Popen([str(wc_bin), "--sample", "--control", str(WC_PORT)],
                                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                wc_key = wait_stable_file(wc_key_path)
                wc_cli = CtrlClient(WC_PORT)
                r = wc_cli.send({"id": 1, "method": "auth", "params": {"token": wc_key}})
                print("WC auth:", r, flush=True)
                if not r.get("ok"):
                    raise RuntimeError(f"WC auth failed: {r}")
                wc_cli.send({"id": 90, "method": "ui.key", "params": {"key": "Escape"}})
                time.sleep(1.5)
                shot(wc_cli, SHOTS / f"wordcraft-themed-{tag}-{slug}.png")
            finally:
                stop(wc_proc, wc_cli)
    finally:
        stop(gc_proc, gc_cli)
    print(f"== done {slug}", flush=True)


if __name__ == "__main__":
    main()
