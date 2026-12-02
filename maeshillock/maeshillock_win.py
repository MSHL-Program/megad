"""Windows-only bits. On other OSes every function returns a harmless empty value,
so the GUI still opens there for development."""

import os

import maeshillock_core as core

try:
    import psutil
except ImportError:
    psutil = None

IS_WIN = os.name == "nt"
if IS_WIN:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

_name_cache = {}
MY_PID = os.getpid()


def _proc_name(pid: int) -> str:
    if pid in _name_cache:
        return _name_cache[pid]
    name = ""
    if psutil is not None:
        try:
            name = psutil.Process(pid).name().lower()
        except Exception:
            name = ""
    if len(_name_cache) > 500:
        _name_cache.clear()
    _name_cache[pid] = name
    return name


def foreground():
    """(hwnd, exe_name, window_title) of the active window, or None."""
    if not IS_WIN:
        return None
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return hwnd, _proc_name(pid.value), buf.value


def idle_seconds() -> float:
    if not IS_WIN:
        return 0.0
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    return ((kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF) / 1000.0


def processes():
    """[(pid, exe_name)] of running processes."""
    if psutil is None:
        return []
    out = []
    for p in psutil.process_iter(["pid", "name"]):
        try:
            name = (p.info["name"] or "").lower()
        except Exception:
            continue
        if name and p.info["pid"] != MY_PID:
            out.append((p.info["pid"], name))
    return out


def close_process(pid: int) -> bool:
    if psutil is None or pid == MY_PID:
        return False
    try:
        p = psutil.Process(pid)
        p.terminate()
        try:
            p.wait(timeout=3)
        except psutil.TimeoutExpired:
            p.kill()
        return True
    except psutil.NoSuchProcess:
        return True
    except Exception as e:
        core.log(f"종료 실패 pid={pid}: {e}")
        return False


def minimize(hwnd) -> None:
    if IS_WIN and hwnd:
        user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE


def running_apps() -> list:
    """Names of programs with a visible window, for the 'add from running programs' picker."""
    if not IS_WIN:
        return sorted({n for _, n in processes()})
    names = set()
    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            n = _proc_name(pid.value)
            if n:
                names.add(n)
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return sorted(names - core.PROTECTED - {"applicationframehost.exe", "textinputhost.exe"})
