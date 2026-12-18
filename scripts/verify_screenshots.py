import json, os, pathlib, socket, subprocess, time

HOME = pathlib.Path.home()
PROJ = pathlib.Path(__file__).resolve().parent.parent
SHOTS = PROJ / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
RUNTIME = pathlib.Path(f"/run/user/{os.getuid()}")

env = os.environ.copy()
env["XDG_RUNTIME_DIR"] = str(RUNTIME)
env["WAYLAND_DISPLAY"] = "wayland-1"

orig_theme = (HOME / ".local/state/omarchy/current/theme.name").read_text().strip()

def wait_file(path: pathlib.Path, timeout=15.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if path.exists() and path.read_text().strip():
            return path.read_text().strip()
        time.sleep(0.2)
    raise RuntimeError(f"Timed out waiting for {path}")

class CtrlClient:
    def __init__(self, port: int):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=15.0)
        self.f = self.sock.makefile("rwb", buffering=0)
        self.buf = b""
        self.nid = 1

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

wc_port = 17981
gc_port = 17979
wc_key_path = HOME / ".config/wordcraft" / f"control-key.local-{wc_port}"
gc_tok_path = RUNTIME / "gridcraft" / f"control-{gc_port}.token"
wc_key_path.unlink(missing_ok=True)
gc_tok_path.unlink(missing_ok=True)

def synced_binary(app: str) -> pathlib.Path:
    """Return the synced binary for the installed version of *app* (builds/<app>-<version>/<app>)."""
    info = json.loads(INSTALLED_JSON.read_text()).get("apps", {}).get(app, {}) if INSTALLED_JSON.exists() else {}
    ver = info.get("version", "")
    path = PROJ / "builds" / f"{app}-{ver}" / app
    if not ver or not path.exists():
        raise SystemExit(f"No synced {app} binary at {path}; run ./reapply.sh first.")
    return path

INSTALLED_JSON = HOME / ".local/share/artcraft-launcher/installed.json"

wc_proc = gc_proc = None
wc_cli = gc_cli = None
try:
    wc_proc = subprocess.Popen(
        [str(synced_binary("wordcraft")), "--sample", "--control", str(wc_port)],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    gc_proc = subprocess.Popen(
        [str(synced_binary("gridcraft")), "--control", str(gc_port)],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    wc_key = wait_file(wc_key_path)
    gc_tok = wait_file(gc_tok_path)
    time.sleep(1.0)

    wc_cli = CtrlClient(wc_port)
    print("WC auth:", wc_cli.send({"id": 1, "method": "auth", "params": {"token": wc_key}}))
    gc_cli = CtrlClient(gc_port)
    print("GC auth:", gc_cli.send({"id": 0, "method": "auth", "params": {"token": gc_tok}}))

    # Put sample values into GridCraft cells to verify cell content colors stay normal
    for cell, val in [("A1", "Item"), ("B1", "Qty"), ("C1", "Total"), ("A2", "Widgets"), ("B2", "12"), ("C2", "=B2*9.5")]:
        gc_cli.send({"id": 10, "method": "engine.execute", "params": {"command": "cell.set", "params": {"cell": cell, "input": val}}})
    time.sleep(1.5)
    wc_cli.send({"id": 90, "method": "ui.key", "params": {"key": "Escape"}})
    gc_cli.send({"id": 90, "method": "ui.key", "params": {"key": "Escape"}})
    time.sleep(0.4)

    print("WC lotr shot:", wc_cli.send({"id": 2, "method": "ui.screenshot", "params": {"path": str(SHOTS / "wordcraft-lotr-dark.png")}}))
    print("GC lotr shot:", gc_cli.send({"id": 2, "method": "ui.screenshot", "params": {"path": str(SHOTS / "gridcraft-lotr-dark.png")}}))

    # Live switch to Catppuccin Latte (light theme)
    subprocess.run(["omarchy", "theme", "set", "Catppuccin Latte"], check=True, stdout=subprocess.DEVNULL)
    time.sleep(1.8)
    print("WC latte shot:", wc_cli.send({"id": 3, "method": "ui.screenshot", "params": {"path": str(SHOTS / "wordcraft-live-catppuccin-latte.png")}}))
    print("GC latte shot:", gc_cli.send({"id": 3, "method": "ui.screenshot", "params": {"path": str(SHOTS / "gridcraft-live-catppuccin-latte.png")}}))

    # Live switch back to lotr (dark theme)
    subprocess.run(["omarchy", "theme", "set", orig_theme], check=True, stdout=subprocess.DEVNULL)
    time.sleep(1.8)
    print("WC back-to-lotr shot:", wc_cli.send({"id": 4, "method": "ui.screenshot", "params": {"path": str(SHOTS / "wordcraft-live-back-to-lotr.png")}}))
    print("GC back-to-lotr shot:", gc_cli.send({"id": 4, "method": "ui.screenshot", "params": {"path": str(SHOTS / "gridcraft-live-back-to-lotr.png")}}))
finally:
    for c in (wc_cli, gc_cli):
        if c:
            c.close()
    for p in (wc_proc, gc_proc):
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
    cur = (HOME / ".local/state/omarchy/current/theme.name").read_text().strip()
    if cur != orig_theme:
        subprocess.run(["omarchy", "theme", "set", orig_theme], check=False, stdout=subprocess.DEVNULL)
