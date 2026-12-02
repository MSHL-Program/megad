"""python tests/test_core.py"""

import os
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="maeshillock_test_"))
os.environ["HOME"] = str(TMP)
os.environ["USERPROFILE"] = str(TMP)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import maeshillock_core as core  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok)))
    print(("  PASS  " if ok else "  FAIL  ") + name + (f"  ({detail})" if detail and not ok else ""))


def ts(y, mo, d, h, mi=0, s=0):
    return datetime(y, mo, d, h, mi, s).timestamp()


print("[data dir]")
check("data dir is under test HOME", str(core.DATA_DIR).startswith(str(TMP)), core.DATA_DIR)

print("[tracker]")
t = core.Tracker(idle_limit=120, max_step=10)
base = ts(2026, 12, 1, 10)
t.tick(base, "chrome.exe", 0)
for i in range(1, 31):                     # 30 ticks x 2s = 60s of chrome
    t.tick(base + i * 2, "chrome.exe", 0)
check("counts active time", abs(t.today()["apps"]["chrome.exe"] - 60) < 0.01, t.today()["apps"])
t.tick(base + 62, "chrome.exe", 300)         # idle 5 min -> not counted
check("skips idle time", abs(t.today()["apps"]["chrome.exe"] - 60) < 0.01)
t.tick(base + 3600, "chrome.exe", 0)       # gap (sleep) -> not counted
check("skips sleep gaps", abs(t.today()["apps"]["chrome.exe"] - 60) < 0.01)
t.tick(base + 3602, "code.exe", 0)
t.add_blocked(base + 3602, 2)
t.add_focus(base + 3602, 1500)
data = core.load_day(date(2026, 12, 1))
check("add_focus saves to disk", data["focus"] == 1500 and data["blocked"] == 2, data)
check("app time saved", abs(data["apps"].get("chrome.exe", 0) - 60) < 0.01)

nxt = ts(2026, 12, 2, 0, 0, 1)
t.tick(nxt - 2, "code.exe", 0)
t.tick(nxt, "code.exe", 0)
t.flush()
check("new day starts a new file", core.day_file(date(2026, 12, 2)).exists())
check("old day keeps its data", abs(core.load_day(date(2026, 12, 1))["apps"]["code.exe"] - 2) < 0.01,
      core.load_day(date(2026, 12, 1))["apps"])
check("time after midnight goes to new day", abs(core.load_day(date(2026, 12, 2))["apps"]["code.exe"] - 2) < 0.01)

wk = core.week_totals(date(2026, 12, 2))
check("week has 7 days, oldest first", len(wk) == 7 and wk[-1][0] == date(2026, 12, 2) and wk[0][0] == date(2026, 11, 26))
check("week sums focus", wk[-2][2] == 1500)

top = core.top_apps({"apps": {"leagueclient.exe": 50, "league of legends.exe": 100, "chrome.exe": 120}})
check("top_apps merges same game and uses friendly names", top[0] == ("리그 오브 레전드", 150), top)

print("[formatting]")
check("fmt_dur minutes", core.fmt_dur(125) == "2분")
check("fmt_dur hours", core.fmt_dur(3 * 3600 + 5 * 60) == "3시간 5분")
check("fmt_clock", core.fmt_clock(50 * 60) == "50:00" and core.fmt_clock(3661) == "1:01:01")

print("[session]")
s = core.start_session(50, strict=True, now=1000)
check("session persisted", core.load_session() == s)
check("remaining", core.session_remaining(s, now=1600) == 2400)
check("strict session can't stop early", not core.can_stop(s, now=1600))
check("strict session can stop when over", core.can_stop(s, now=1000 + 50 * 60))
s2 = core.start_session(10, strict=False, now=0)
check("normal session can stop", core.can_stop(s2, now=1))
core.end_session("test")
check("session removed", core.load_session() is None)

print("[blocking]")
cfg = core.load_config()
apps, sites = core.block_rules(cfg, pro=False)
check("free uses built-in game list", "leagueclient.exe" in apps and sites == [])
cfg["block_apps"] = ["Steam", "C:\\Games\\Foo.exe", "explorer.exe", ""]
apps, sites = core.block_rules(cfg, pro=True)
check("pro uses own list, normalized", apps == {"steam.exe", "foo.exe"}, apps)
check("pro gets site keywords", "youtube" in sites)
procs = [(1, "steam.exe"), (2, "chrome.exe"), (3, "explorer.exe"), (4, "Foo.exe")]
kill, hwnd, site = core.find_violations(procs, (99, "chrome.exe", "고양이 영상 - YouTube - Chrome"), apps, sites)
check("closes blocked apps only", kill == [(1, "steam.exe"), (4, "Foo.exe")], kill)
check("minimizes blocked site in browser", hwnd == 99 and site == "youtube")
_, hwnd, _ = core.find_violations([], (99, "winword.exe", "youtube 발표 자료.docx"), apps, sites)
check("ignores keyword in non-browser windows", hwnd is None)
_, hwnd, _ = core.find_violations([], (99, "chrome.exe", "수학 문제 풀이"), apps, sites)
check("allows other sites", hwnd is None)

print("[password]")
h = core.hash_password("1234")
check("right password", core.check_password("1234", h))
check("wrong password", not core.check_password("12345", h))
check("no password set = allowed", core.check_password("x", ""))
check("broken hash = denied", not core.check_password("1234", "garbage"))

print("[license]")
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
priv = Ed25519PrivateKey.generate()
raw = priv.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
key = core.make_license("order-123", raw)
check("valid key", core.license_info(key, pub) == "order-123")
check("key works with spaces/lowercase pasted", core.license_info("  " + key.lower() + "\n", pub) == "order-123")
bad = key[:-3] + ("A" if key[-3] != "A" else "B") + key[-2:]
check("tampered key rejected", core.license_info(bad, pub) is None)
other = Ed25519PrivateKey.generate().public_key().public_bytes(
    serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
check("key from another signer rejected", core.license_info(key, other) is None)
check("garbage rejected", core.license_info("hello", pub) is None)
check("no public key = Pro can't activate", core.license_info(key, "") is None)

print("[config]")
c = core.load_config()
c["focus_minutes"] = 25
core.save_config(c)
check("config round-trip", core.load_config()["focus_minutes"] == 25)
core.CONFIG_FILE.write_text("{broken", encoding="utf-8")
check("broken config falls back to defaults", core.load_config()["focus_minutes"] == 50)

failed = [n for n, ok in RESULTS if not ok]
print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
sys.exit(1 if failed else 0)
