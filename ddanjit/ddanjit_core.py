"""딴짓제로 core: usage stats, focus sessions, blocking rules, Pro license, password.

Nothing here touches Windows APIs, so it runs (and is tested) on any OS.
"""

import base64
import hashlib
import hmac
import json
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path

APP_NAME = "딴짓제로"
DATA_DIR = Path.home() / ".ddanjitzero"
USAGE_DIR = DATA_DIR / "usage"
CONFIG_FILE = DATA_DIR / "config.json"
SESSION_FILE = DATA_DIR / "session.json"
LOG_FILE = DATA_DIR / "log.txt"

# Filled in by `python tools/make_license.py init` (see README). Empty = Pro can't be activated yet.
LICENSE_PUBLIC_KEY = ""

FREE_BLOCK_APPS = [
    "leagueclient.exe", "league of legends.exe",
    "valorant.exe", "valorant-win64-shipping.exe",
    "maplestory.exe", "fifa4zf.exe", "suddenattack.exe",
    "overwatch.exe", "tslgame.exe", "lostark.exe",
    "minecraft.exe", "robloxplayerbeta.exe",
]
DEFAULT_BLOCK_SITES = ["youtube", "netflix", "instagram", "tiktok", "twitch", "치지직", "숲"]
BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "whale.exe", "opera.exe", "brave.exe"}
PROTECTED = {
    "explorer.exe", "system", "svchost.exe", "csrss.exe", "winlogon.exe", "lsass.exe",
    "services.exe", "smss.exe", "dwm.exe", "taskmgr.exe", "ddanjitzero.exe",
    "python.exe", "pythonw.exe",
}
FRIENDLY = {
    "chrome.exe": "Chrome", "msedge.exe": "Edge", "firefox.exe": "Firefox", "whale.exe": "웨일",
    "explorer.exe": "파일 탐색기", "kakaotalk.exe": "카카오톡", "discord.exe": "디스코드",
    "code.exe": "VS Code", "winword.exe": "Word", "excel.exe": "Excel", "powerpnt.exe": "PowerPoint",
    "hwp.exe": "한글", "notepad.exe": "메모장", "steam.exe": "Steam",
    "leagueclient.exe": "리그 오브 레전드", "league of legends.exe": "리그 오브 레전드",
    "valorant.exe": "발로란트", "valorant-win64-shipping.exe": "발로란트",
    "maplestory.exe": "메이플스토리", "fifa4zf.exe": "FC 온라인", "suddenattack.exe": "서든어택",
    "overwatch.exe": "오버워치", "tslgame.exe": "배틀그라운드", "lostark.exe": "로스트아크",
    "minecraft.exe": "마인크래프트", "robloxplayerbeta.exe": "로블록스",
}

DEFAULT_CONFIG = {
    "focus_minutes": 50,
    "block_apps": list(FREE_BLOCK_APPS),
    "block_sites": list(DEFAULT_BLOCK_SITES),
    "idle_limit": 120,
    "license": "",
    "password": "",
}


def log(msg: str) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except OSError:
        pass


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(_read_json(CONFIG_FILE, {}))
    return cfg


def save_config(cfg: dict) -> None:
    _write_json(CONFIG_FILE, cfg)


def friendly(exe: str) -> str:
    exe = exe.lower()
    if exe in FRIENDLY:
        return FRIENDLY[exe]
    return exe[:-4] if exe.endswith(".exe") else exe


def fmt_dur(sec: float) -> str:
    m = int(sec) // 60
    h, m = divmod(m, 60)
    if h:
        return f"{h}시간 {m}분" if m else f"{h}시간"
    return f"{m}분"


def fmt_clock(sec: float) -> str:
    sec = max(0, int(sec + 0.999))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


# ---------------------------------------------------------------- usage

def day_file(d: date) -> Path:
    return USAGE_DIR / f"{d.isoformat()}.json"


def load_day(d: date) -> dict:
    data = _read_json(day_file(d), {})
    data.setdefault("apps", {})
    data.setdefault("focus", 0)
    data.setdefault("blocked", 0)
    return data


def week_totals(today: date, days: int = 7) -> list:
    """[(date, total_seconds, focus_seconds)] oldest first."""
    out = []
    for i in range(days - 1, -1, -1):
        d = today - timedelta(days=i)
        data = load_day(d)
        out.append((d, sum(data["apps"].values()), data["focus"]))
    return out


class Tracker:
    """Adds foreground-app time to today's file. Skips idle time and sleep gaps."""

    def __init__(self, idle_limit: float = 120, max_step: float = 10):
        self.idle_limit = idle_limit
        self.max_step = max_step
        self.day = None
        self.data = None
        self.last = None
        self.dirty = False

    def _ensure_day(self, d: date) -> None:
        if self.day != d:
            self.flush()
            self.day = d
            self.data = load_day(d)

    def tick(self, now: float, app, idle: float) -> None:
        d = datetime.fromtimestamp(now).date()
        self._ensure_day(d)
        step = 0.0 if self.last is None else now - self.last
        self.last = now
        if step <= 0 or step > self.max_step:
            return
        if idle >= self.idle_limit:
            return
        if app:
            apps = self.data["apps"]
            apps[app] = apps.get(app, 0) + step
            self.dirty = True

    def add_focus(self, now: float, seconds: float) -> None:
        self._ensure_day(datetime.fromtimestamp(now).date())
        self.data["focus"] += max(0.0, seconds)
        self.dirty = True
        self.flush()

    def add_blocked(self, now: float, n: int = 1) -> None:
        self._ensure_day(datetime.fromtimestamp(now).date())
        self.data["blocked"] += n
        self.dirty = True

    def today(self) -> dict:
        if self.data is None:
            self._ensure_day(date.today())
        return self.data

    def flush(self) -> None:
        if self.dirty and self.day is not None:
            try:
                _write_json(day_file(self.day), self.data)
                self.dirty = False
            except OSError as e:
                log(f"사용 기록 저장 실패: {e}")


def top_apps(data: dict, n: int = 8) -> list:
    items = sorted(data["apps"].items(), key=lambda kv: kv[1], reverse=True)
    merged = {}
    for exe, sec in items:
        name = friendly(exe)
        merged[name] = merged.get(name, 0) + sec
    return sorted(merged.items(), key=lambda kv: kv[1], reverse=True)[:n]


# ---------------------------------------------------------------- focus session

def load_session():
    s = _read_json(SESSION_FILE, None)
    if not isinstance(s, dict) or "end" not in s:
        return None
    return s


def start_session(minutes: float, strict: bool, now: float = None) -> dict:
    now = time.time() if now is None else now
    s = {"start": now, "end": now + minutes * 60, "strict": bool(strict)}
    _write_json(SESSION_FILE, s)
    log(f"집중 시작: {minutes:g}분" + (" (강제 모드)" if strict else ""))
    return s


def end_session(reason: str) -> None:
    try:
        SESSION_FILE.unlink()
    except FileNotFoundError:
        pass
    log(f"집중 끝: {reason}")


def session_remaining(s, now: float = None) -> float:
    if not s:
        return 0
    now = time.time() if now is None else now
    return max(0.0, s["end"] - now)


def can_stop(s, now: float = None) -> bool:
    """A strict session can't be stopped until its time is up."""
    return not s or not s.get("strict") or session_remaining(s, now) <= 0


# ---------------------------------------------------------------- blocking

def normalize_app(name: str) -> str:
    name = name.strip().strip('"').lower()
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    if name and "." not in name:
        name += ".exe"
    return name


def block_rules(cfg: dict, pro: bool) -> tuple:
    """Free: the built-in game list. Pro: the user's own app list plus site keywords."""
    apps = cfg["block_apps"] if pro else FREE_BLOCK_APPS
    apps = {normalize_app(a) for a in apps} - PROTECTED - {""}
    sites = [s.strip().lower() for s in cfg["block_sites"] if s.strip()] if pro else []
    return apps, sites


def find_violations(procs, fg, apps: set, sites: list) -> tuple:
    """procs: [(pid, exe_name)], fg: (hwnd, exe_name, title) or None.
    Returns (pids_to_close [(pid, exe)], hwnd_to_minimize or None, site_keyword or None)."""
    kill = [(pid, name) for pid, name in procs if name and name.lower() in apps]
    hwnd, site = None, None
    if fg and sites:
        f_hwnd, f_exe, title = fg
        if f_exe and f_exe.lower() in BROWSERS and title:
            low = title.lower()
            for kw in sites:
                if kw in low:
                    hwnd, site = f_hwnd, kw
                    break
    return kill, hwnd, site


# ---------------------------------------------------------------- password

def hash_password(pw: str, salt: bytes = None) -> str:
    salt = os.urandom(16) if salt is None else salt
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, 200_000)
    return salt.hex() + ":" + dk.hex()


def check_password(pw: str, stored: str) -> bool:
    if not stored:
        return True
    try:
        salt_hex, dk_hex = stored.split(":")
        return hmac.compare_digest(hash_password(pw, bytes.fromhex(salt_hex)), stored)
    except ValueError:
        return False


# ---------------------------------------------------------------- license (Ed25519)

def _b32(data: bytes) -> str:
    return base64.b32encode(data).decode().rstrip("=")


def _unb32(s: str) -> bytes:
    s = "".join(s.split()).replace("-", "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def license_info(key: str, public_key: str = None):
    """Returns the buyer id string if the key is valid, else None."""
    public_key = LICENSE_PUBLIC_KEY if public_key is None else public_key
    if not key or not public_key:
        return None
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.exceptions import InvalidSignature
        raw = _unb32(key)
        payload, sig = raw[:-64], raw[-64:]
        if not payload.startswith(b"DJZ1:"):
            return None
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(sig, payload)
        return payload[5:].decode("utf-8")
    except (InvalidSignature, ValueError, ImportError):
        return None
    except Exception:
        return None


def make_license(buyer_id: str, private_key_bytes: bytes) -> str:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    payload = b"DJZ1:" + buyer_id.encode("utf-8")
    sig = Ed25519PrivateKey.from_private_bytes(private_key_bytes).sign(payload)
    k = _b32(payload + sig)
    return "-".join(k[i:i + 6] for i in range(0, len(k), 6))
