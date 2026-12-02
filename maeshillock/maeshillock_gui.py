"""매실락 GUI: focus timer, usage stats, tray icon."""

import os
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from datetime import date
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

import maeshillock_core as core
import maeshillock_win as win

VERSION = "0.1.0"
BUY_URL = ""  # 결제 페이지 주소 (토스페이먼츠 / 페이앱 / Gumroad 등). 비어 있으면 '준비 중' 안내.
PRO_PRICE = "9,900원"

BG = "#0d0f12"
HEAD = "#06070a"
CARD = "#161a1f"
LINE = "#262c33"
BTN = "#1e232a"
BTN_HOVER = "#2a313a"
ACCENT = "#86c46b"
ACCENT_HOVER = "#9dd383"
ACCENT_DIM = "#2f4a2a"
BLUE = "#5b9cff"
DANGER = "#ef5350"
TEXT = "#f3f5f7"
MUTED = "#8a939c"

INSTANCE_PORT = 47392
AUTOSTART_NAME = "MaeshilLock"
RUN_KEY = "Software\\Microsoft\\Windows\\" + "Current" + "Version\\" + "Run"
TICK = 2.0
UNLOCK_SECONDS = 300


def resource(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return base / name


def autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --tray'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = pyw if pyw.exists() else Path(sys.executable)
    return f'"{exe}" "{Path(__file__).resolve()}" --tray'


def autostart_enabled() -> bool:
    if os.name != "nt":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, AUTOSTART_NAME)
            return True
    except OSError:
        return False


def set_autostart(on: bool) -> bool:
    if os.name != "nt":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, AUTOSTART_NAME, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, AUTOSTART_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError as e:
        core.log(f"자동 실행 설정 실패: {e}")
        return False


def claim_single_instance():
    import socket
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        srv.bind(("127.0.0.1", INSTANCE_PORT))
        srv.listen(2)
        return srv
    except OSError:
        srv.close()
        try:
            with socket.create_connection(("127.0.0.1", INSTANCE_PORT), timeout=2) as c:
                c.sendall(b"show")
        except OSError:
            pass
        return None


def dark_titlebar(w) -> None:
    if os.name != "nt":
        return
    try:
        import ctypes
        w.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(w.winfo_id())
        val = ctypes.c_int(1)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
    except Exception:
        pass


class App:
    def __init__(self, root: tk.Tk, start_hidden: bool = False, instance_sock=None):
        self.root = root
        self.cfg = core.load_config()
        self.pro = core.license_info(self.cfg["license"]) is not None
        self.session = core.load_session()
        if self.session and core.session_remaining(self.session) <= 0:
            self._finish_session(completed=True, quiet=True)
        self.tracker = core.Tracker(idle_limit=self.cfg["idle_limit"])
        self.lock = threading.Lock()
        self.ui_queue = queue.Queue()
        self.stop_evt = threading.Event()
        self.unlocked_until = 0.0
        self.last_notice = {}
        self.minutes = tk.IntVar(value=int(self.cfg["focus_minutes"]))
        self.strict = tk.BooleanVar(value=False)
        self.tray = None
        self.tray_notified = False

        root.title(f"{core.APP_NAME} {VERSION}")
        root.geometry("760x600")
        root.minsize(700, 540)
        root.configure(bg=BG)
        try:
            root.iconbitmap(default=str(resource("icon.ico")))
        except Exception:
            pass
        self._style()
        self._build()
        dark_titlebar(root)
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        if "autostart" not in self.cfg:
            self.cfg["autostart"] = True
            if getattr(sys, "frozen", False):
                set_autostart(True)
            core.save_config(self.cfg)

        self._setup_tray()
        if instance_sock is not None:
            threading.Thread(target=self._listen_instance, args=(instance_sock,), daemon=True).start()
        if start_hidden and self.tray is not None:
            root.withdraw()

        threading.Thread(target=self._worker, daemon=True).start()
        root.after(100, self._drain)
        root.after(200, self._refresh)
        core.log(f"시작 (v{VERSION}, {'Pro' if self.pro else '무료'})")

    # ------------------------------------------------------------ style / layout

    def _style(self):
        fam = "Malgun Gothic" if os.name == "nt" else "WenQuanYi Zen Hei"
        self.fam = fam
        self.f_norm = (fam, 10)
        self.f_small = (fam, 9)
        self.f_bold = (fam, 10, "bold")
        self.f_big = (fam, 13, "bold")
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure(".", background=BG, foreground=TEXT, fieldbackground=BTN, bordercolor=LINE,
                     lightcolor=LINE, darkcolor=LINE, troughcolor=BTN, focuscolor=ACCENT,
                     selectbackground=ACCENT_DIM, selectforeground=TEXT, insertcolor=TEXT, font=self.f_norm)
        st.configure("TButton", padding=(14, 8), background=BTN, foreground=TEXT,
                     bordercolor=LINE, lightcolor=BTN, darkcolor=BTN, focusthickness=0)
        st.map("TButton", background=[("disabled", BG), ("active", BTN_HOVER)],
               foreground=[("disabled", "#4b525a")])
        st.configure("Accent.TButton", font=(fam, 12, "bold"), padding=(26, 12), foreground="#0f1a0c",
                     background=ACCENT, bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT)
        st.map("Accent.TButton", background=[("disabled", ACCENT_DIM), ("active", ACCENT_HOVER)])
        st.configure("Stop.TButton", font=(fam, 12, "bold"), padding=(26, 12), foreground=TEXT,
                     background=BTN, bordercolor=DANGER, lightcolor=BTN, darkcolor=BTN)
        st.map("Stop.TButton", background=[("disabled", BG), ("active", BTN_HOVER)],
               foreground=[("disabled", "#4b525a")])
        st.configure("Dur.TButton", padding=(12, 6))
        st.configure("Small.TButton", padding=(10, 6))
        st.configure("DurOn.TButton", padding=(12, 6), background=ACCENT_DIM, bordercolor=ACCENT,
                     lightcolor=ACCENT_DIM, darkcolor=ACCENT_DIM)
        st.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(18, 8, 18, 0))
        st.configure("TNotebook.Tab", background=BG, foreground=MUTED, padding=(18, 8), borderwidth=0,
                     font=self.f_bold)
        st.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", TEXT)],
               lightcolor=[("selected", CARD)], bordercolor=[("selected", LINE)])
        st.configure("TCheckbutton", background=CARD, foreground=TEXT, indicatorbackground=BTN,
                     indicatorforeground=ACCENT)
        st.map("TCheckbutton", background=[("active", CARD)], foreground=[("disabled", MUTED)])
        st.configure("TEntry", fieldbackground=BTN, foreground=TEXT, padding=6)
        st.configure("TSpinbox", fieldbackground=BTN, foreground=TEXT, arrowcolor=TEXT, padding=4)
        st.configure("Vertical.TScrollbar", background=BTN, troughcolor=CARD, arrowcolor=MUTED)

    def _card(self, parent, **pack):
        c = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        c.pack(**pack)
        return c

    def _build(self):
        r = self.root
        head = tk.Frame(r, bg=HEAD, height=62)
        head.pack(fill="x")
        head.pack_propagate(False)
        try:
            self.logo = tk.PhotoImage(file=str(resource("assets/mark_small.png")))
            tk.Label(head, image=self.logo, bg=HEAD).pack(side="left", padx=(18, 10))
        except Exception:
            self.logo = None
        tk.Label(head, text=core.APP_NAME, font=(self.fam, 16, "bold"), fg=TEXT, bg=HEAD).pack(side="left")
        self.badge = tk.Label(head, font=(self.fam, 9, "bold"), bg=HEAD, cursor="hand2", padx=10, pady=4)
        self.badge.pack(side="right", padx=18)
        self.badge.bind("<Button-1>", lambda e: self.open_pro())
        tk.Frame(r, bg=LINE, height=1).pack(fill="x")

        self.nb = ttk.Notebook(r)
        self.nb.pack(fill="both", expand=True)
        self.tab_focus = tk.Frame(self.nb, bg=BG)
        self.tab_today = tk.Frame(self.nb, bg=BG)
        self.tab_week = tk.Frame(self.nb, bg=BG)
        self.tab_set = tk.Frame(self.nb, bg=BG)
        for t, name in [(self.tab_focus, "집중"), (self.tab_today, "오늘"),
                        (self.tab_week, "이번 주"), (self.tab_set, "설정")]:
            self.nb.add(t, text=name)
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self._refresh_tab())
        self._build_focus()
        self._build_today()
        self._build_week()
        self._build_settings()
        self._update_badge()

    def _build_focus(self):
        c = self._card(self.tab_focus, fill="both", expand=True, padx=18, pady=(14, 18))
        self.lbl_state = tk.Label(c, text="", font=self.f_big, bg=CARD, fg=MUTED)
        self.lbl_state.pack(pady=(26, 0))
        self.lbl_clock = tk.Label(c, text="", font=(self.fam, 64, "bold"), bg=CARD, fg=TEXT)
        self.lbl_clock.pack(pady=(2, 6))

        self.dur_row = tk.Frame(c, bg=CARD)
        self.dur_row.pack()
        self.dur_btns = {}
        for m in (25, 50, 90):
            b = ttk.Button(self.dur_row, text=f"{m}분", style="Dur.TButton", command=lambda m=m: self.set_minutes(m))
            b.pack(side="left", padx=3)
            self.dur_btns[m] = b
        tk.Label(self.dur_row, text="직접", font=self.f_small, bg=CARD, fg=MUTED).pack(side="left", padx=(12, 4))
        self.spin = ttk.Spinbox(self.dur_row, from_=1, to=600, width=5, textvariable=self.minutes,
                                command=self._minutes_changed)
        self.spin.pack(side="left")
        self.spin.bind("<KeyRelease>", lambda e: self._minutes_changed())
        tk.Label(self.dur_row, text="분", font=self.f_small, bg=CARD, fg=MUTED).pack(side="left", padx=4)

        self.chk_strict = ttk.Checkbutton(c, variable=self.strict,
                                          text="강제 모드: 시간이 끝날 때까지 멈추거나 끌 수 없어요")
        self.chk_strict.pack(pady=(16, 0))

        self.btn_main = ttk.Button(c, text="", command=self.toggle_session)
        self.btn_main.pack(pady=(18, 8))
        self.lbl_rules = tk.Label(c, text="", font=self.f_small, bg=CARD, fg=MUTED, justify="center")
        self.lbl_rules.pack()
        self.lbl_today_mini = tk.Label(c, text="", font=self.f_norm, bg=CARD, fg=TEXT)
        self.lbl_today_mini.pack(side="bottom", pady=18)

    def _build_today(self):
        c = self._card(self.tab_today, fill="both", expand=True, padx=18, pady=(14, 18))
        self.lbl_today_total = tk.Label(c, text="", font=self.f_big, bg=CARD, fg=TEXT, anchor="w")
        self.lbl_today_total.pack(fill="x", padx=20, pady=(18, 0))
        self.lbl_today_sub = tk.Label(c, text="", font=self.f_small, bg=CARD, fg=MUTED, anchor="w")
        self.lbl_today_sub.pack(fill="x", padx=20, pady=(2, 8))
        self.cv_today = tk.Canvas(c, bg=CARD, highlightthickness=0)
        self.cv_today.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        self.cv_today.bind("<Configure>", lambda e: self._draw_today())

    def _build_week(self):
        c = self._card(self.tab_week, fill="both", expand=True, padx=18, pady=(14, 18))
        self.lbl_week = tk.Label(c, text="", font=self.f_big, bg=CARD, fg=TEXT, anchor="w")
        self.lbl_week.pack(fill="x", padx=20, pady=(18, 0))
        self.lbl_week_sub = tk.Label(c, text="", font=self.f_small, bg=CARD, fg=MUTED, anchor="w")
        self.lbl_week_sub.pack(fill="x", padx=20, pady=(2, 8))
        self.cv_week = tk.Canvas(c, bg=CARD, highlightthickness=0)
        self.cv_week.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        self.cv_week.bind("<Configure>", lambda e: self._draw_week())

    def _build_settings(self):
        t = self.tab_set
        cols = tk.Frame(t, bg=BG)
        cols.pack(fill="both", expand=True, padx=18, pady=(14, 6))
        cols.columnconfigure(0, weight=1, uniform="c")
        cols.columnconfigure(1, weight=1, uniform="c")
        cols.rowconfigure(0, weight=1)

        def list_card(col, title, sub):
            c = tk.Frame(cols, bg=CARD, highlightthickness=1, highlightbackground=LINE)
            c.grid(row=0, column=col, sticky="nsew", padx=(0, 6) if col == 0 else (6, 0))
            tk.Label(c, text=title, font=self.f_bold, bg=CARD, fg=TEXT, anchor="w").pack(fill="x", padx=14, pady=(12, 0))
            tk.Label(c, text=sub, font=self.f_small, bg=CARD, fg=MUTED, anchor="w", justify="left",
                     wraplength=300).pack(fill="x", padx=14, pady=(2, 6))
            lb = tk.Listbox(c, bg=BTN, fg=TEXT, selectbackground=ACCENT_DIM, highlightthickness=0,
                            bd=0, font=self.f_norm, activestyle="none")
            lb.pack(fill="both", expand=True, padx=14)
            row = tk.Frame(c, bg=CARD)
            row.pack(fill="x", padx=14, pady=10)
            return lb, row

        self.lb_apps, row = list_card(0, "막을 프로그램", "집중하는 동안 켜지면 바로 닫아요.")
        self.btn_app_pick = ttk.Button(row, text="실행 중에서 추가", style="Small.TButton", command=self.add_app_running)
        self.btn_app_pick.pack(side="left")
        self.btn_app_add = ttk.Button(row, text="직접 입력", style="Small.TButton", command=self.add_app_manual)
        self.btn_app_add.pack(side="left", padx=6)
        self.btn_app_del = ttk.Button(row, text="삭제", style="Small.TButton", command=lambda: self.remove_item("block_apps", self.lb_apps))
        self.btn_app_del.pack(side="right")

        self.lb_sites, row = list_card(1, "막을 사이트 (Pro)",
                                       "브라우저 창 제목에 이 단어가 있으면 창을 내려요. 예: youtube")
        self.btn_site_add = ttk.Button(row, text="추가", style="Small.TButton", command=self.add_site)
        self.btn_site_add.pack(side="left")
        self.btn_site_del = ttk.Button(row, text="삭제", style="Small.TButton", command=lambda: self.remove_item("block_sites", self.lb_sites))
        self.btn_site_del.pack(side="right")

        bottom = tk.Frame(t, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        bottom.pack(fill="x", padx=18, pady=(6, 18))
        self.auto_var = tk.BooleanVar(value=autostart_enabled() if os.name == "nt" else self.cfg.get("autostart", True))
        ttk.Checkbutton(bottom, text="윈도우 시작할 때 자동 실행", variable=self.auto_var,
                        command=self.toggle_autostart).pack(side="left", padx=14, pady=12)
        self.btn_pw = ttk.Button(bottom, text="", command=self.password_menu)
        self.btn_pw.pack(side="right", padx=14, pady=10)
        self._fill_lists()

    def _fill_lists(self):
        apps = self.cfg["block_apps"] if self.pro else core.FREE_BLOCK_APPS
        self.lb_apps.delete(0, "end")
        seen = set()
        for a in apps:
            label = f"{core.friendly(a)}   ({a})" if core.friendly(a) != a[:-4] else a
            if label not in seen:
                seen.add(label)
                self.lb_apps.insert("end", label)
        self.lb_apps.app_keys = list(apps)
        self.lb_sites.delete(0, "end")
        for s in self.cfg["block_sites"]:
            self.lb_sites.insert("end", s)
        self.lb_sites.configure(fg=TEXT if self.pro else MUTED)
        self.btn_pw.configure(text="비밀번호 잠금 해제" if self.cfg["password"]
                              else "비밀번호 잠금 설정" + ("" if self.pro else " (Pro)"))

    def _update_badge(self):
        if self.pro:
            self.badge.configure(text="PRO", fg="#0f1a0c", bg=ACCENT, cursor="arrow", highlightthickness=0)
        else:
            self.badge.configure(text=f"Pro 업그레이드  {PRO_PRICE}", fg=ACCENT, bg=HEAD,
                                 highlightthickness=1, highlightbackground=ACCENT)
        self.chk_strict.configure(state="normal" if self.pro else "disabled",
                                  text="강제 모드: 시간이 끝날 때까지 멈추거나 끌 수 없어요" + ("" if self.pro else " (Pro)"))

    # ------------------------------------------------------------ periodic refresh

    def _refresh(self):
        self._refresh_focus()
        self._refresh_tab()
        self._refresh_tray()
        self.root.after(1000, self._refresh)

    def _refresh_tab(self):
        idx = self.nb.index("current")
        if idx == 1:
            self._draw_today()
        elif idx == 2:
            self._draw_week()

    def _today(self) -> dict:
        with self.lock:
            d = self.tracker.today()
            return {"apps": dict(d["apps"]), "focus": d["focus"], "blocked": d["blocked"]}

    def _refresh_focus(self):
        s = self.session
        apps, sites = core.block_rules(self.cfg, self.pro)
        if s:
            rem = core.session_remaining(s)
            self.lbl_state.configure(text="강제 모드로 집중 중" if s.get("strict") else "집중 중", fg=ACCENT)
            self.lbl_clock.configure(text=core.fmt_clock(rem), fg=ACCENT)
            stoppable = core.can_stop(s)
            self.btn_main.configure(text="멈추기" if stoppable else "끝날 때까지 멈출 수 없어요",
                                    style="Stop.TButton", state="normal" if stoppable else "disabled")
            for w in self.dur_row.winfo_children():
                try:
                    w.configure(state="disabled")
                except tk.TclError:
                    pass
            self.chk_strict.configure(state="disabled")
        else:
            m = self._get_minutes()
            self.lbl_state.configure(text="집중할 시간을 고르세요", fg=MUTED)
            self.lbl_clock.configure(text=core.fmt_clock(m * 60), fg=TEXT)
            self.btn_main.configure(text="집중 시작", style="Accent.TButton", state="normal")
            for w in self.dur_row.winfo_children():
                try:
                    w.configure(state="normal")
                except tk.TclError:
                    pass
            for mm, b in self.dur_btns.items():
                b.configure(style="DurOn.TButton" if mm == m else "Dur.TButton")
            self.chk_strict.configure(state="normal" if self.pro else "disabled")
        parts = [f"프로그램 {len(apps)}개"]
        if sites:
            parts.append(f"사이트 {len(sites)}개")
        rule = " · ".join(parts) + "를 막아요"
        if not self.pro:
            rule += "\n무료 버전은 기본 게임 목록만 막아요. 원하는 프로그램과 사이트는 Pro에서 고를 수 있어요."
        self.lbl_rules.configure(text=rule)
        t = self._today()
        self.lbl_today_mini.configure(
            text=f"오늘 집중 {core.fmt_dur(t['focus'])}  ·  PC 사용 {core.fmt_dur(sum(t['apps'].values()))}"
                 f"  ·  막은 횟수 {t['blocked']}회")

    def _get_minutes(self) -> int:
        try:
            m = int(self.minutes.get())
        except (tk.TclError, ValueError):
            m = int(self.cfg["focus_minutes"])
        return max(1, min(600, m))

    def set_minutes(self, m: int):
        self.minutes.set(m)
        self._minutes_changed()

    def _minutes_changed(self):
        m = self._get_minutes()
        if m != self.cfg["focus_minutes"]:
            self.cfg["focus_minutes"] = m
            core.save_config(self.cfg)
        self._refresh_focus()

    def _draw_today(self):
        cv = self.cv_today
        cv.delete("all")
        t = self._today()
        total = sum(t["apps"].values())
        self.lbl_today_total.configure(text=f"오늘 PC 사용 {core.fmt_dur(total)}")
        self.lbl_today_sub.configure(
            text=f"집중 {core.fmt_dur(t['focus'])} · 막은 횟수 {t['blocked']}회 · 자리를 비운 시간은 빼고 셉니다")
        items = core.top_apps(t, 9)
        w = max(cv.winfo_width(), 200)
        if not items:
            cv.create_text(w / 2, 80, text="아직 기록이 없어요. 켜 두면 프로그램별 사용 시간이 쌓여요.",
                           fill=MUTED, font=self.f_norm)
            return
        top = items[0][1] or 1
        label_w, y, bar_h = 130, 8, 22
        for name, sec in items:
            cv.create_text(0, y + bar_h / 2, text=name[:16], anchor="w", fill=TEXT, font=self.f_norm)
            bw = (w - label_w - 90) * sec / top
            cv.create_rectangle(label_w, y, label_w + max(bw, 3), y + bar_h, fill=ACCENT, width=0)
            cv.create_text(label_w + max(bw, 3) + 8, y + bar_h / 2, text=core.fmt_dur(sec), anchor="w",
                           fill=MUTED, font=self.f_small)
            y += bar_h + 12

    def _draw_week(self):
        cv = self.cv_week
        cv.delete("all")
        w, h = max(cv.winfo_width(), 200), max(cv.winfo_height(), 200)
        if not self.pro:
            self.lbl_week.configure(text="이번 주 리포트")
            self.lbl_week_sub.configure(text="요일별 PC 사용 시간과 집중 시간을 한눈에 봐요.")
            cv.create_text(w / 2, h / 2 - 30, text="🔒  Pro에서 볼 수 있어요", fill=TEXT, font=self.f_big)
            cv.create_text(w / 2, h / 2 + 4, text="일주일 동안 어디에 시간을 썼는지, 집중은 얼마나 했는지 보여드려요.",
                           fill=MUTED, font=self.f_norm)
            btn = tk.Label(cv, text=f"  Pro 업그레이드  {PRO_PRICE}  ", bg=ACCENT, fg="#0f1a0c",
                           font=self.f_bold, cursor="hand2", pady=6)
            btn.bind("<Button-1>", lambda e: self.open_pro())
            cv.create_window(w / 2, h / 2 + 48, window=btn)
            return
        with self.lock:
            self.tracker.flush()
        days = core.week_totals(date.today())
        total = sum(d[1] for d in days)
        focus = sum(d[2] for d in days)
        self.lbl_week.configure(text=f"최근 7일 PC 사용 {core.fmt_dur(total)}")
        self.lbl_week_sub.configure(text=f"집중 {core.fmt_dur(focus)} · 하루 평균 사용 {core.fmt_dur(total / 7)}")
        peak = max([d[1] for d in days] + [d[2] for d in days] + [3600])
        names = "월화수목금토일"
        base, top_pad = h - 34, 24
        slot = w / 7
        bw = min(26, slot / 3)
        for i, (d, tot, foc) in enumerate(days):
            cx = slot * i + slot / 2
            for val, col, dx in ((tot, BLUE, -bw / 2 - 2), (foc, ACCENT, bw / 2 + 2)):
                bh = (base - top_pad) * val / peak
                cv.create_rectangle(cx + dx - bw / 2, base - bh, cx + dx + bw / 2, base, fill=col, width=0)
            cv.create_text(cx, base + 16, text=("오늘" if d == date.today() else names[d.weekday()]),
                           fill=TEXT if d == date.today() else MUTED, font=self.f_small)
            if tot:
                cv.create_text(cx, base - (base - top_pad) * max(tot, foc) / peak - 10,
                               text=f"{tot / 3600:.1f}h", fill=MUTED, font=self.f_small)
        cv.create_rectangle(4, 4, 14, 14, fill=BLUE, width=0)
        cv.create_text(20, 9, text="PC 사용", anchor="w", fill=MUTED, font=self.f_small)
        cv.create_rectangle(84, 4, 94, 14, fill=ACCENT, width=0)
        cv.create_text(100, 9, text="집중", anchor="w", fill=MUTED, font=self.f_small)

    # ------------------------------------------------------------ session

    def toggle_session(self):
        if self.session:
            self.stop_session()
        else:
            self.start_session()

    def start_session(self, minutes: int = None):
        if self.session:
            return
        m = minutes or self._get_minutes()
        strict = bool(self.strict.get()) and self.pro
        if strict and not messagebox.askyesno(
                core.APP_NAME, f"강제 모드로 {m}분 동안 집중할까요?\n\n시간이 끝날 때까지 멈추거나 프로그램을 끌 수 없어요.",
                parent=self.root):
            return
        self.session = core.start_session(m, strict)
        self._refresh_focus()
        self.notify(f"{m}분 집중 시작! 딴짓 프로그램은 자동으로 닫을게요.")

    def stop_session(self):
        s = self.session
        if not s:
            return
        if not core.can_stop(s):
            messagebox.showinfo(core.APP_NAME, "강제 모드라서 시간이 끝날 때까지 멈출 수 없어요.", parent=self.root)
            return
        if not self.require_password("집중을 멈추려면 비밀번호를 입력하세요."):
            return
        if not messagebox.askyesno(core.APP_NAME, f"아직 {core.fmt_clock(core.session_remaining(s))} 남았어요.\n그래도 멈출까요?",
                                   parent=self.root):
            return
        self._finish_session(completed=False)

    def _finish_session(self, completed: bool, quiet: bool = False):
        s = self.session
        if not s:
            return
        now = time.time()
        spent = min(now, s["end"]) - s["start"]
        tracker = getattr(self, "tracker", None)
        if tracker is None:
            tracker = core.Tracker()
            tracker.add_focus(now, spent)
        else:
            with self.lock:
                tracker.add_focus(now, spent)
        self.session = None
        core.end_session("완료" if completed else f"중간에 멈춤 ({core.fmt_dur(spent)})")
        if not quiet:
            if completed:
                self.notify(f"집중 완료! {core.fmt_dur(spent)} 동안 집중했어요. 잠깐 쉬어도 좋아요.")
            self._refresh_focus()

    # ------------------------------------------------------------ worker (background thread)

    def _worker(self):
        last_flush = time.time()
        while not self.stop_evt.wait(TICK):
            try:
                self._tick()
            except Exception as e:
                core.log(f"감시 오류: {e}")
            if time.time() - last_flush > 30:
                with self.lock:
                    self.tracker.flush()
                last_flush = time.time()

    def _tick(self):
        now = time.time()
        fg = win.foreground()
        idle = win.idle_seconds()
        with self.lock:
            self.tracker.tick(now, fg[1] if fg else None, idle)
        s = self.session
        if not s:
            return
        if core.session_remaining(s, now) <= 0:
            self.ui(lambda: self._finish_session(completed=True))
            return
        apps, sites = core.block_rules(self.cfg, self.pro)
        kill, hwnd, site = core.find_violations(win.processes(), fg, apps, sites)
        closed = set()
        for pid, exe in kill:
            if win.close_process(pid):
                closed.add(exe)
        if hwnd:
            win.minimize(hwnd)
        blocked = len(closed) + (1 if hwnd else 0)
        if blocked:
            with self.lock:
                self.tracker.add_blocked(now, blocked)
            rem = core.fmt_dur(core.session_remaining(s, now) + 59)
            for exe in closed:
                self.notify_once(exe, f"{core.friendly(exe)}을(를) 닫았어요. 집중 끝까지 {rem} 남았어요.")
            if site:
                self.notify_once("site:" + site, f"'{site}' 창을 내렸어요. 집중 끝까지 {rem} 남았어요.")
            core.log(f"차단: {', '.join(sorted(closed))}{' / 사이트 ' + site if site else ''}")

    # ------------------------------------------------------------ settings actions

    def require_password(self, why: str) -> bool:
        if not self.cfg["password"] or time.time() < self.unlocked_until:
            return True
        self.show_window()
        pw = simpledialog.askstring(core.APP_NAME, why, show="*", parent=self.root)
        if pw is None:
            return False
        if core.check_password(pw, self.cfg["password"]):
            self.unlocked_until = time.time() + UNLOCK_SECONDS
            return True
        messagebox.showerror(core.APP_NAME, "비밀번호가 틀렸어요.", parent=self.root)
        return False

    def _change_cfg(self, key, value):
        self.cfg[key] = value
        core.save_config(self.cfg)
        self._fill_lists()
        self._refresh_focus()

    def _can_edit(self) -> bool:
        if not self.pro:
            self.open_pro()
            return False
        if self.session and not core.can_stop(self.session):
            messagebox.showinfo(core.APP_NAME, "강제 모드 중에는 설정을 바꿀 수 없어요.", parent=self.root)
            return False
        return self.require_password("설정을 바꾸려면 비밀번호를 입력하세요.")

    def add_app_running(self):
        if not self._can_edit():
            return
        names = [n for n in win.running_apps() if n not in self.cfg["block_apps"]]
        if not names:
            messagebox.showinfo(core.APP_NAME, "추가할 수 있는 실행 중인 프로그램이 없어요.", parent=self.root)
            return
        dlg = tk.Toplevel(self.root, bg=CARD)
        dlg.title("실행 중인 프로그램")
        dlg.geometry("340x420")
        dlg.transient(self.root)
        dark_titlebar(dlg)
        tk.Label(dlg, text="막을 프로그램을 고르세요 (여러 개 가능)", font=self.f_norm, bg=CARD, fg=TEXT
                 ).pack(padx=14, pady=(12, 6), anchor="w")
        lb = tk.Listbox(dlg, selectmode="multiple", bg=BTN, fg=TEXT, selectbackground=ACCENT_DIM,
                        highlightthickness=0, bd=0, font=self.f_norm)
        lb.pack(fill="both", expand=True, padx=14)
        for n in names:
            lb.insert("end", f"{core.friendly(n)}   ({n})")

        def ok():
            picked = [names[i] for i in lb.curselection()]
            if picked:
                self._change_cfg("block_apps", self.cfg["block_apps"] + picked)
            dlg.destroy()
        ttk.Button(dlg, text="추가", style="Accent.TButton", command=ok).pack(pady=12)

    def add_app_manual(self):
        if not self._can_edit():
            return
        v = simpledialog.askstring(core.APP_NAME, "프로그램 실행 파일 이름을 입력하세요.\n예: steam.exe, kakaotalk.exe",
                                   parent=self.root)
        if not v:
            return
        name = core.normalize_app(v)
        if name in core.PROTECTED:
            messagebox.showwarning(core.APP_NAME, f"{name}은(는) 윈도우에 꼭 필요해서 막을 수 없어요.", parent=self.root)
            return
        if name not in self.cfg["block_apps"]:
            self._change_cfg("block_apps", self.cfg["block_apps"] + [name])

    def add_site(self):
        if not self._can_edit():
            return
        v = simpledialog.askstring(core.APP_NAME, "막을 사이트 이름이나 단어를 입력하세요.\n예: youtube, 웹툰",
                                   parent=self.root)
        v = (v or "").strip().lower()
        if v and v not in self.cfg["block_sites"]:
            self._change_cfg("block_sites", self.cfg["block_sites"] + [v])

    def remove_item(self, key, lb):
        sel = lb.curselection()
        if not sel or not self._can_edit():
            return
        items = list(self.cfg[key])
        if key == "block_apps":
            labels = list(lb.get(0, "end"))
            target = labels[sel[0]]
            items = [a for a in items if not (target == a or target.endswith(f"({a})"))]
        else:
            items.pop(sel[0])
        self._change_cfg(key, items)

    def password_menu(self):
        if not self._can_edit():
            return
        if self.cfg["password"]:
            if messagebox.askyesno(core.APP_NAME, "비밀번호 잠금을 해제할까요?", parent=self.root):
                self._change_cfg("password", "")
            return
        pw = simpledialog.askstring(core.APP_NAME, "비밀번호를 정하세요 (4자 이상).\n집중 멈추기, 설정 변경, 프로그램 종료에 필요해요.",
                                    show="*", parent=self.root)
        if not pw:
            return
        if len(pw) < 4:
            messagebox.showwarning(core.APP_NAME, "4자 이상으로 정해 주세요.", parent=self.root)
            return
        if simpledialog.askstring(core.APP_NAME, "한 번 더 입력하세요.", show="*", parent=self.root) != pw:
            messagebox.showerror(core.APP_NAME, "두 비밀번호가 달라요.", parent=self.root)
            return
        self._change_cfg("password", core.hash_password(pw))
        messagebox.showinfo(core.APP_NAME, "비밀번호 잠금을 켰어요.", parent=self.root)

    def toggle_autostart(self):
        on = bool(self.auto_var.get())
        if not on and not self.require_password("자동 실행을 끄려면 비밀번호를 입력하세요."):
            self.auto_var.set(True)
            return
        set_autostart(on)
        self.cfg["autostart"] = on
        core.save_config(self.cfg)

    def open_pro(self):
        if self.pro:
            return
        dlg = tk.Toplevel(self.root, bg=CARD)
        dlg.title(f"{core.APP_NAME} Pro")
        dlg.geometry("440x470")
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dark_titlebar(dlg)
        tk.Label(dlg, text=f"{core.APP_NAME} Pro", font=(self.fam, 18, "bold"), bg=CARD, fg=ACCENT
                 ).pack(pady=(22, 2))
        tk.Label(dlg, text=f"한 번 결제로 계속 사용 · {PRO_PRICE}", font=self.f_norm, bg=CARD, fg=MUTED).pack()
        feats = tk.Frame(dlg, bg=CARD)
        feats.pack(pady=16, padx=30, fill="x")
        for f in ("원하는 프로그램 막기 (게임, 메신저 등)",
                  "유튜브·넷플릭스 같은 사이트 막기",
                  "강제 모드: 끝날 때까지 못 멈춰요",
                  "비밀번호 잠금: 자녀 PC 관리용",
                  "이번 주 리포트"):
            tk.Label(feats, text="✓  " + f, font=self.f_norm, bg=CARD, fg=TEXT, anchor="w").pack(fill="x", pady=2)

        def buy():
            if BUY_URL:
                webbrowser.open(BUY_URL)
            else:
                messagebox.showinfo(core.APP_NAME, "구매 페이지를 준비하고 있어요.", parent=dlg)
        ttk.Button(dlg, text="구매하기", style="Accent.TButton", command=buy).pack()
        tk.Label(dlg, text="구매 후 받은 라이선스 키를 붙여 넣으세요", font=self.f_small, bg=CARD, fg=MUTED
                 ).pack(pady=(18, 4))
        key_var = tk.StringVar()
        ttk.Entry(dlg, textvariable=key_var, width=44).pack(padx=30)

        def activate():
            key = key_var.get().strip()
            who = core.license_info(key)
            if who is None:
                messagebox.showerror(core.APP_NAME, "올바른 라이선스 키가 아니에요.\n복사할 때 빠진 글자가 없는지 확인해 주세요.",
                                     parent=dlg)
                return
            self.cfg["license"] = key
            core.save_config(self.cfg)
            self.pro = True
            core.log("Pro 활성화")
            self._update_badge()
            self._fill_lists()
            self._refresh_focus()
            dlg.destroy()
            messagebox.showinfo(core.APP_NAME, "Pro가 활성화됐어요. 고마워요!", parent=self.root)
        ttk.Button(dlg, text="활성화", command=activate).pack(pady=10)

    # ------------------------------------------------------------ tray / window

    def ui(self, fn):
        self.ui_queue.put(fn)

    def _drain(self):
        try:
            while True:
                self.ui_queue.get_nowait()()
        except queue.Empty:
            pass
        self.root.after(100, self._drain)

    def notify(self, msg: str):
        core.log(msg)
        if self.tray is not None:
            try:
                self.tray.notify(msg, core.APP_NAME)
            except Exception:
                pass

    def notify_once(self, key: str, msg: str, every: float = 15):
        now = time.time()
        if now - self.last_notice.get(key, 0) >= every:
            self.last_notice[key] = now
            self.notify(msg)

    def _setup_tray(self):
        try:
            import pystray
            from PIL import Image
        except Exception as e:
            core.log(f"트레이 사용 불가: {e}")
            return
        try:
            img = Image.open(resource("icon.ico"))
        except Exception:
            img = Image.new("RGB", (64, 64), ACCENT)
        M = pystray.MenuItem
        menu = pystray.Menu(
            M(f"{core.APP_NAME} 열기", lambda: self.ui(self.show_window), default=True),
            M(lambda item: self._tray_session_text(), lambda: self.ui(self._tray_session),
              enabled=lambda item: not self.session),
            pystray.Menu.SEPARATOR,
            M("완전히 종료", lambda: self.ui(self.quit_app), enabled=lambda item: core.can_stop(self.session)),
        )
        try:
            self.tray = pystray.Icon("MaeshilLock", img, core.APP_NAME, menu)
            threading.Thread(target=self.tray.run, daemon=True).start()
        except Exception as e:
            core.log(f"트레이 생성 실패: {e}")
            self.tray = None

    def _tray_session_text(self) -> str:
        if self.session:
            return f"집중 중 · {core.fmt_clock(core.session_remaining(self.session))} 남음"
        return f"{self._get_minutes()}분 집중 시작"

    def _tray_session(self):
        if not self.session:
            self.start_session()

    def _refresh_tray(self):
        if self.tray is None:
            return
        try:
            title = core.APP_NAME
            if self.session:
                title += f" - 집중 중 ({core.fmt_clock(core.session_remaining(self.session))})"
            self.tray.title = title
            self.tray.update_menu()
        except Exception:
            pass

    def _listen_instance(self, srv):
        while True:
            try:
                conn, _ = srv.accept()
                with conn:
                    if conn.recv(16) == b"show":
                        self.ui(self.show_window)
            except OSError:
                return

    def show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def on_close(self):
        if self.tray is None:
            self.quit_app()
            return
        self.root.withdraw()
        if not self.tray_notified:
            self.tray_notified = True
            self.notify("창을 닫아도 시계 옆에서 계속 기록하고 있어요.")

    def quit_app(self):
        if not core.can_stop(self.session):
            self.show_window()
            messagebox.showinfo(core.APP_NAME, "강제 모드 중에는 끌 수 없어요.", parent=self.root)
            return
        if not self.require_password("프로그램을 끄려면 비밀번호를 입력하세요."):
            return
        if self.session and not messagebox.askyesno(core.APP_NAME, "집중 중이에요. 끄면 집중도 멈춰요.\n끌까요?",
                                                    parent=self.root):
            return
        if self.session:
            self._finish_session(completed=False, quiet=True)
        self.stop_evt.set()
        with self.lock:
            self.tracker.flush()
        if self.tray is not None:
            try:
                self.tray.stop()
            except Exception:
                pass
        core.log("종료")
        self.root.destroy()


def main():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    sock = claim_single_instance()
    if sock is None:
        return
    root = tk.Tk()
    App(root, start_hidden="--tray" in sys.argv, instance_sock=sock)
    root.mainloop()


if __name__ == "__main__":
    main()
