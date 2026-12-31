import asyncio, json, os, re, shutil, subprocess
from pathlib import Path
import decky

CPU = Path("/sys/devices/system/cpu/cpufreq")
GPU = Path("/sys/class/devfreq/3d00000.gpu")
THERMAL = Path("/sys/class/thermal")
FACTORY = Path("/usr/share/pocknix/power-profiles.conf")
CONFIG = Path(decky.DECKY_PLUGIN_SETTINGS_DIR) / "settings.json"
POLICIES = ("policy0", "policy4", "policy7")
WANTED = {"policy0": 1804800, "policy4": 1766400, "policy7": 1977600,
          "gpu_min": 587000000, "gpu_max": 670000000}
SECTION = """
[profile.Custom]
label = Custom
underclock = none
cpu_max = 1.0
gpu_min = 0.63
gpu_max = 0.73
"""

def run(*cmd):
    # Decky's bundled LD_LIBRARY_PATH breaks system tools
    env = {k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20, env=env)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except Exception as e:
        return False, str(e)

def read(p):
    return Path(p).read_text().strip()

def freqs():
    out = {p: sorted(int(x) for x in read(CPU / p / "scaling_available_frequencies").split()) for p in POLICIES}
    out["gpu"] = sorted(int(x) for x in read(GPU / "available_frequencies").split())
    return out

def snap(avail, v):
    return max([f for f in avail if f <= v] or avail[:1])

def clean(values, av):
    s = {**WANTED, **values}
    out = {p: snap(av[p], s[p]) for p in POLICIES}
    out["gpu_max"] = snap(av["gpu"], s["gpu_max"])
    out["gpu_min"] = min(snap(av["gpu"], s["gpu_min"]), out["gpu_max"])
    return out

def load():
    try:
        c = json.loads(CONFIG.read_text())
    except Exception:
        c = {}
    c.setdefault("global", {})
    c.setdefault("games", {})
    return c

def store(c):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(c, indent=1))
    tmp.replace(CONFIG)

def active_profile():
    ok, out = run("busctl", "get-property", "org.pocknix.Perf", "/org/pocknix/Perf",
                  "org.pocknix.Perf1", "Profile")
    m = re.search(r'"(.*)"', out)
    return m.group(1) if ok and m else ""

def write(path, value):
    if int(read(path)) != value:
        Path(path).write_text(str(value))

def apply(s):
    for p in POLICIES:
        write(CPU / p / "scaling_max_freq", s[p])
    # keep min <= max at every step
    if s["gpu_min"] > int(read(GPU / "max_freq")):
        write(GPU / "max_freq", s["gpu_max"])
        write(GPU / "min_freq", s["gpu_min"])
    else:
        write(GPU / "min_freq", s["gpu_min"])
        write(GPU / "max_freq", s["gpu_max"])

def has_section():
    try:
        return re.search(r"^\[profile\.Custom\]\s*$", FACTORY.read_text(), re.M) is not None
    except OSError:
        return False

class Plugin:
    appid = None
    task = None
    error = ""

    def current(self):
        c = load()
        return clean(c["games"].get(str(self.appid), c["global"]), freqs())

    def tick(self):
        try:
            if active_profile() == "Custom":
                apply(self.current())
            self.error = ""
        except Exception as e:
            if str(e) != self.error:
                decky.logger.error(f"apply failed: {e}")
            self.error = str(e)

    async def loop(self):
        while True:
            self.tick()
            await asyncio.sleep(3)

    async def set_game(self, appid):
        if appid != self.appid:
            self.appid = appid
            self.tick()

    async def get_state(self):
        av = freqs()
        temps = {"cpu": 0, "gpu": 0}
        for z in THERMAL.glob("thermal_zone*"):
            try:
                kind, t = read(z / "type")[:3], int(read(z / "temp")) // 1000
            except (OSError, ValueError):
                continue
            if kind in temps:
                temps[kind] = max(temps[kind], t)
        now = {p: int(read(CPU / p / "scaling_cur_freq")) for p in POLICIES}
        now["gpu"] = int(read(GPU / "cur_freq"))
        return {"freqs": av, "values": self.current(), "profile": active_profile(),
                "per_game": str(self.appid) in load()["games"], "has_section": has_section(),
                "now": now, "temps": temps, "error": self.error}

    async def save(self, values):
        c = load()
        key, v = str(self.appid), clean(values, freqs())
        if key in c["games"]:
            c["games"][key] = v
        else:
            c["global"] = v
        store(c)
        self.tick()

    async def set_per_game(self, enabled):
        c = load()
        if self.appid is not None:
            if enabled:
                c["games"][str(self.appid)] = self.current()
            else:
                c["games"].pop(str(self.appid), None)
            store(c)
            self.tick()

    async def restore_profile(self):
        backup = CONFIG.parent / "power-profiles.conf.bak"
        added = False
        try:
            if not has_section():
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(FACTORY, backup)
                text = FACTORY.read_text()
                FACTORY.write_text(text.rstrip("\n") + "\n" + SECTION)
                added = True
            ok, out = run("systemctl", "restart", "pocknix-perfd")
            await asyncio.sleep(2)
            listed, profiles = run("pocknix-perf", "profiles")
            if not (ok and listed and "Custom" in profiles):
                raise RuntimeError(out or profiles or "Custom is not listed")
        except Exception as e:
            if added:
                shutil.copy2(backup, FACTORY)
                run("systemctl", "restart", "pocknix-perfd")
            return {"ok": False, "detail": str(e)}
        return {"ok": True, "detail": "Custom profile is available"}

    async def activate(self):
        ok, out = run("pocknix-perf", "profile", "Custom")
        self.tick()
        return {"ok": ok, "detail": "Custom is active" if ok else out}

    async def _main(self):
        self.task = asyncio.get_event_loop().create_task(self.loop())

    async def _unload(self):
        if self.task:
            self.task.cancel()
        if active_profile() == "Custom":
            run("pocknix-perf", "reload")  # hand the limits back to Pocknix
