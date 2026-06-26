#!/usr/bin/env pythonw
"""
Desktop Pomodoro Timer — 桌面番茄钟
A compact, feature-rich productivity timer for Windows.
Double-click to run (uses pythonw to suppress the console window).

Controls:
    Space  — Start / Pause
    R      — Reset current session
    S      — Skip current session
    Esc    — Minimize to taskbar
"""

import tkinter as tk
from tkinter import ttk
import winsound
import json
import os
from pathlib import Path

# ═══════════════════════════════════════════════════════════
#  Constants
# ═══════════════════════════════════════════════════════════

SETTINGS_DIR  = Path.home() / ".pomodoro"
SETTINGS_FILE = SETTINGS_DIR / "settings.json"

DEFAULT_SETTINGS = {
    "work":                25,   # minutes
    "short_break":          5,
    "long_break":          15,
    "long_break_interval":  4,   # sessions before a long break
    "always_on_top":       True,
    "sound_enabled":       True,
    "auto_start":          True,
}

C = {  # colour palette — blue theme
    "work":        "#4a9eff",
    "short_break": "#64b5f6",
    "long_break":  "#1565c0",
    "bg":          "#0d1b2a",
    "card":        "#12263a",
    "surface":     "#1b3a5c",
    "text":        "#e8edf2",
    "muted":       "#7b93ad",
    "ring_bg":     "#162d45",
}

LABEL = {
    "work":        "专注工作",
    "short_break": "短暂休息",
    "long_break":  "长休息",
}

# ═══════════════════════════════════════════════════════════
#  Settings persistence
# ═══════════════════════════════════════════════════════════

class Settings:
    """Read / write settings as JSON under %HOME%/.pomodoro/"""

    def __init__(self):
        self.data = DEFAULT_SETTINGS.copy()
        self.load()

    def load(self):
        try:
            if SETTINGS_FILE.exists():
                raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                self.data.update(raw)
        except Exception:
            pass

    def save(self):
        try:
            SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(
                json.dumps(self.data, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception:
            pass

    def __getitem__(self, key):
        return self.data.get(key, DEFAULT_SETTINGS[key])

    def __setitem__(self, key, value):
        self.data[key] = value

# ═══════════════════════════════════════════════════════════
#  Main application window
# ═══════════════════════════════════════════════════════════

class PomodoroApp:
    WIDTH  = 360
    HEIGHT = 500

    def __init__(self):
        self.s = Settings()

        # ── timer state ────────────────────────────────
        self.mode          = "work"
        self.total_sec     = self.s["work"] * 60
        self.remaining     = self.total_sec
        self.running       = False
        self._after_id     = None
        self.completed     = 0
        self.session       = 1          # 1-based, ≤ long_break_interval

        # ── build window ───────────────────────────────
        self.root = tk.Tk()
        self._setup_root()
        self._build_title_bar(self.root)
        self._build_body(self.root)
        self._bind_keys()
        self._update_display()
        self._apply_always_on_top()
        self._center()
        self.root.mainloop()

    # ── Root window ────────────────────────────────────
    def _setup_root(self):
        self.root.overrideredirect(True)
        self.root.configure(bg=C["bg"])
        self.root.geometry(f"{self.WIDTH}x{self.HEIGHT}")
        self.root.resizable(False, False)
        # Round corners hint on Windows 11
        try:
            from ctypes import windll
            windll.dwmapi.DwmSetWindowAttribute(
                windll.user32.GetForegroundWindow(), 33,
                b'\x02\x00\x00\x00', 4)
        except Exception:
            pass

    def _center(self):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - self.WIDTH)  // 2
        y = (sh - self.HEIGHT) // 2
        self.root.geometry(f"+{x}+{y}")

    def _apply_always_on_top(self):
        self.root.wm_attributes("-topmost", self.s["always_on_top"])

    # ── Custom title bar ───────────────────────────────
    def _build_title_bar(self, parent):
        bar = tk.Frame(parent, bg=C["bg"], height=40, cursor="fleur")
        bar.pack(fill=tk.X)
        bar.pack_propagate(False)

        title = tk.Label(bar, text="🍅 番茄钟", fg=C["text"], bg=C["bg"],
                         font=("Microsoft YaHei UI", 11, "bold"))
        title.pack(side=tk.LEFT, padx=(14, 0))

        btns = tk.Frame(bar, bg=C["bg"])
        btns.pack(side=tk.RIGHT, padx=8)

        # pin (always-on-top toggle)
        self._pin_lbl = tk.Label(btns, text="📌", fg=C["muted"], bg=C["bg"],
                                 font=("Segoe UI", 12), cursor="hand2")
        self._pin_lbl.pack(side=tk.LEFT, padx=4)
        self._pin_lbl.bind("<Button-1>", self._toggle_topmost)
        self._refresh_pin()

        # settings gear
        gear = tk.Label(btns, text="⚙", fg=C["muted"], bg=C["bg"],
                        font=("Segoe UI", 14), cursor="hand2")
        gear.pack(side=tk.LEFT, padx=4)
        gear.bind("<Button-1>", self._settings_dialog)

        # close ✕
        close = tk.Label(btns, text="✕", fg=C["muted"], bg=C["bg"],
                         font=("Segoe UI", 14), cursor="hand2")
        close.pack(side=tk.LEFT, padx=(4, 0))
        close.bind("<Button-1>",  self._quit)
        close.bind("<Enter>",     lambda e: close.configure(fg=C["work"]))
        close.bind("<Leave>",     lambda e: close.configure(fg=C["muted"]))

        # drag support — bind on bar + title
        for w in (bar, title):
            w.bind("<Button-1>",   self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)

    def _drag_start(self, event):
        self._dx = event.x_root - self.root.winfo_x()
        self._dy = event.y_root - self.root.winfo_y()

    def _drag_move(self, event):
        self.root.geometry(f"+{event.x_root - self._dx}+{event.y_root - self._dy}")

    def _toggle_topmost(self, event=None):
        cur = self.root.wm_attributes("-topmost")
        self.s["always_on_top"] = not cur
        self.root.wm_attributes("-topmost", not cur)
        self._refresh_pin()

    def _refresh_pin(self):
        self._pin_lbl.configure(fg=C["work"] if self.s["always_on_top"] else C["muted"])

    def _quit(self, event=None):
        self._stop()
        self.s.save()
        self.root.destroy()

    # ── Body ───────────────────────────────────────────
    def _build_body(self, parent):
        body = tk.Frame(parent, bg=C["bg"])
        body.pack(fill=tk.BOTH, expand=True, padx=20, pady=(8, 18))
        self._build_ring(body)
        self._build_modes(body)
        self._build_controls(body)
        self._build_stats(body)

    # ── Circular progress ring ─────────────────────────
    def _build_ring(self, parent):
        frame = tk.Frame(parent, bg=C["bg"])
        frame.pack(pady=(6, 18))

        SIZE  = 230
        PAD   = 16
        self.canvas = tk.Canvas(frame, width=SIZE, height=SIZE,
                                bg=C["bg"], highlightthickness=0)
        self.canvas.pack()

        # background track
        self.canvas.create_arc(
            PAD, PAD, SIZE - PAD, SIZE - PAD,
            start=90, extent=-359.999,
            outline=C["ring_bg"], width=8, style="arc",
        )
        # progress arc (coloured)
        self._arc = self.canvas.create_arc(
            PAD, PAD, SIZE - PAD, SIZE - PAD,
            start=90, extent=-359.999,
            outline=C["work"], width=8, style="arc",
        )

        # centred text
        self._timer_var  = tk.StringVar(value="25:00")
        self._state_var  = tk.StringVar(value="准备开始")
        tk.Label(frame, textvariable=self._timer_var,
                 fg=C["text"], bg=C["bg"],
                 font=("Consolas", 44)).place(relx=0.5, rely=0.40, anchor=tk.CENTER)
        tk.Label(frame, textvariable=self._state_var,
                 fg=C["muted"], bg=C["bg"],
                 font=("Microsoft YaHei UI", 10)).place(relx=0.5, rely=0.66, anchor=tk.CENTER)

    # ── Mode selector ──────────────────────────────────
    def _build_modes(self, parent):
        outer = tk.Frame(parent, bg=C["bg"])
        outer.pack(pady=(0, 16))

        inner = tk.Frame(outer, bg=C["surface"])
        inner.pack()

        self._mode_btns = {}
        items = [("work", "🍅 工作"), ("short_break", "☕ 短休"), ("long_break", "🌿 长休")]
        for key, text in items:
            lbl = tk.Label(inner, text=text, fg=C["muted"], bg=C["surface"],
                           font=("Microsoft YaHei UI", 10), cursor="hand2",
                           padx=12, pady=6)
            lbl.pack(side=tk.LEFT, padx=2, pady=2)
            lbl.bind("<Button-1>", lambda e, k=key: self._switch_mode(k))
            self._mode_btns[key] = lbl
        self._refresh_modes()

    def _refresh_modes(self):
        for key, lbl in self._mode_btns.items():
            if key == self.mode:
                lbl.configure(fg="#fff", bg=C[key])
            else:
                lbl.configure(fg=C["muted"], bg=C["surface"])

    # ── Play / Reset / Skip ────────────────────────────
    def _build_controls(self, parent):
        row = tk.Frame(parent, bg=C["bg"])
        row.pack(pady=(0, 20))

        # Reset ↺
        r = tk.Label(row, text="↺", fg=C["text"], bg=C["bg"],
                     font=("Segoe UI", 18), cursor="hand2", padx=12)
        r.pack(side=tk.LEFT, padx=10)
        r.bind("<Button-1>", lambda e: self._reset())

        # Play / Pause ▶ ⏸
        self._play_btn = tk.Label(row, text="▶", fg=C["text"], bg=C["card"],
                                  font=("Segoe UI", 22, "bold"), cursor="hand2",
                                  width=3)
        self._play_btn.pack(side=tk.LEFT, padx=10)
        self._play_btn.bind("<Button-1>", lambda e: self._toggle())

        # Skip ⏭
        s = tk.Label(row, text="⏭", fg=C["text"], bg=C["bg"],
                     font=("Segoe UI", 18), cursor="hand2", padx=12)
        s.pack(side=tk.LEFT, padx=10)
        s.bind("<Button-1>", lambda e: self._skip())

    # ── Stats row ──────────────────────────────────────
    def _build_stats(self, parent):
        frame = tk.Frame(parent, bg=C["bg"])
        frame.pack()

        self._done_var = tk.StringVar(value="0")
        tk.Label(frame, textvariable=self._done_var,
                 fg=C["text"], bg=C["bg"],
                 font=("Consolas", 26, "bold")).pack()
        tk.Label(frame, text="完成", fg=C["muted"], bg=C["bg"],
                 font=("Microsoft YaHei UI", 9)).pack()

        self._round_var = tk.StringVar(value=self._round_text())
        tk.Label(frame, textvariable=self._round_var,
                 fg=C["muted"], bg=C["bg"],
                 font=("Microsoft YaHei UI", 9)).pack(pady=(10, 0))

    # ── Keyboard shortcuts ─────────────────────────────
    def _bind_keys(self):
        self.root.bind("<Key-space>", lambda e: self._toggle())
        self.root.bind("<Key-r>",     lambda e: self._reset())
        self.root.bind("<Key-s>",     lambda e: self._skip())
        self.root.bind("<Escape>",    lambda e: self.root.iconify())

    # ═══════════════════════════════════════════════════
    #  Timer engine
    # ═══════════════════════════════════════════════════

    def _switch_mode(self, mode):
        self._stop()
        self.mode      = mode
        self.total_sec  = self.s[mode] * 60
        self.remaining = self.total_sec
        self._refresh_modes()
        self._update_display()

    def _toggle(self):
        self._pause() if self.running else self._start()

    def _start(self):
        if self.remaining <= 0:
            self.remaining = self.total_sec
        self.running = True
        self._play_btn.configure(text="⏸")
        self._state_var.set(LABEL[self.mode])
        self._tick()

    def _pause(self):
        self._stop()
        self._play_btn.configure(text="▶")
        self._state_var.set("已暂停")

    def _stop(self):
        self.running = False
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None

    def _reset(self):
        self._stop()
        self.remaining = self.total_sec
        self._play_btn.configure(text="▶")
        self._state_var.set("准备开始")
        self._update_display()

    def _skip(self):
        self._stop()
        self.remaining = 0
        self._on_complete()

    def _tick(self):
        if not self.running:
            return
        if self.remaining <= 0:
            self._stop()
            self._on_complete()
            return
        self.remaining -= 1
        self._update_display()
        self._after_id = self.root.after(1000, self._tick)

    def _on_complete(self):
        # Sound
        if self.s["sound_enabled"]:
            try:
                winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS)
            except Exception:
                pass

        # Flash taskbar
        try:
            self.root.wm_attributes("-topmost", True)
            self.root.wm_attributes("-topmost", self.s["always_on_top"])
        except Exception:
            pass

        if self.mode == "work":
            self.completed += 1
            self._done_var.set(str(self.completed))
            self.session   += 1
            if self.session > self.s["long_break_interval"]:
                self.session  = 1
                next_mode = "long_break"
            else:
                next_mode = "short_break"
        else:
            next_mode = "work"

        self._round_var.set(self._round_text())
        self._switch_mode(next_mode)

        if self.s["auto_start"]:
            self._start()

    # ═══════════════════════════════════════════════════
    #  Display helpers
    # ═══════════════════════════════════════════════════

    def _update_display(self):
        m = self.remaining // 60
        s = self.remaining % 60
        self._timer_var.set(f"{m:02d}:{s:02d}")

        frac   = self.remaining / max(self.total_sec, 1)
        extent = -359.999 * frac
        self.canvas.itemconfig(self._arc, extent=extent, outline=C[self.mode])

    def _round_text(self):
        return f"第 {self.session} / {self.s['long_break_interval']} 轮"

    # ═══════════════════════════════════════════════════
    #  Settings dialog
    # ═══════════════════════════════════════════════════

    def _settings_dialog(self, event=None):
        dlg = tk.Toplevel(self.root)
        dlg.title("设置")
        dlg.configure(bg=C["card"])
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        DW, DH = 300, 380
        dlg.update_idletasks()
        mx, my = self.root.winfo_x(), self.root.winfo_y()
        mw, mh = self.WIDTH, self.HEIGHT
        dlg.geometry(f"{DW}x{DH}+{mx + (mw - DW)//2}+{my + (mh - DH)//2}")

        # --- title ---
        tk.Label(dlg, text="⚙ 设置", fg=C["text"], bg=C["card"],
                 font=("Microsoft YaHei UI", 14, "bold")).pack(pady=(20, 14))

        form = tk.Frame(dlg, bg=C["card"])
        form.pack(padx=28, fill=tk.X)

        spins = {}
        fields = [
            ("🍅 工作时长（分钟）",  "work"),
            ("☕ 短休息时长（分钟）", "short_break"),
            ("🌿 长休息时长（分钟）", "long_break"),
        ]
        for label, key in fields:
            row = tk.Frame(form, bg=C["card"])
            row.pack(fill=tk.X, pady=5)
            tk.Label(row, text=label, fg=C["muted"], bg=C["card"],
                     font=("Microsoft YaHei UI", 10)).pack(side=tk.LEFT)

            var = tk.StringVar(value=str(self.s[key]))
            spins[key] = var
            sb = tk.Spinbox(row, textvariable=var, from_=1, to=120, width=5,
                            font=("Consolas", 12), bg=C["surface"], fg=C["text"],
                            buttonbackground=C["surface"], justify=tk.CENTER,
                            relief=tk.FLAT, insertbackground=C["text"],
                            readonlybackground=C["surface"])
            sb.pack(side=tk.RIGHT)

        # interval
        irow = tk.Frame(form, bg=C["card"])
        irow.pack(fill=tk.X, pady=5)
        tk.Label(irow, text="长休息间隔（轮）", fg=C["muted"], bg=C["card"],
                 font=("Microsoft YaHei UI", 10)).pack(side=tk.LEFT)
        intv = tk.StringVar(value=str(self.s["long_break_interval"]))
        tk.Spinbox(irow, textvariable=intv, from_=1, to=10, width=5,
                   font=("Consolas", 12), bg=C["surface"], fg=C["text"],
                   buttonbackground=C["surface"], justify=tk.CENTER,
                   relief=tk.FLAT, insertbackground=C["text"],
                   readonlybackground=C["surface"]).pack(side=tk.RIGHT)

        # --- separator ---
        tk.Frame(dlg, bg=C["ring_bg"], height=1).pack(fill=tk.X, padx=28, pady=(14, 8))

        # --- toggles ---
        chk_frame = tk.Frame(dlg, bg=C["card"])
        chk_frame.pack(padx=28, fill=tk.X, pady=(0, 10))

        auto_var  = tk.BooleanVar(value=self.s["auto_start"])
        sound_var = tk.BooleanVar(value=self.s["sound_enabled"])

        for var, text in [(auto_var, "自动开始下一阶段"), (sound_var, "启用提示音")]:
            cb = tk.Checkbutton(chk_frame, text=text, variable=var,
                                bg=C["card"], fg=C["text"], selectcolor=C["surface"],
                                activebackground=C["card"], activeforeground=C["text"],
                                font=("Microsoft YaHei UI", 10))
            cb.pack(anchor=tk.W, pady=4)

        # --- save / cancel ---
        actions = tk.Frame(dlg, bg=C["card"])
        actions.pack(pady=(6, 20))

        def do_save():
            for key, var in spins.items():
                try:
                    self.s[key] = max(1, int(var.get()))
                except ValueError:
                    pass
            try:
                self.s["long_break_interval"] = max(1, int(intv.get()))
            except ValueError:
                pass
            self.s["auto_start"]    = auto_var.get()
            self.s["sound_enabled"] = sound_var.get()
            self.s.save()

            # reflect changes immediately
            self.total_sec = self.s[self.mode] * 60
            if not self.running:
                self.remaining = self.total_sec
            self._round_var.set(self._round_text())
            self._refresh_modes()
            self._update_display()
            dlg.destroy()

        save = tk.Label(actions, text="保存", fg="#fff", bg=C["work"],
                        font=("Microsoft YaHei UI", 11, "bold"),
                        cursor="hand2", padx=26, pady=6)
        save.pack(side=tk.LEFT, padx=8)
        save.bind("<Button-1>", lambda e: do_save())

        cancel = tk.Label(actions, text="取消", fg=C["muted"], bg=C["surface"],
                          font=("Microsoft YaHei UI", 11),
                          cursor="hand2", padx=26, pady=6)
        cancel.pack(side=tk.LEFT, padx=8)
        cancel.bind("<Button-1>", lambda e: dlg.destroy())

# ═══════════════════════════════════════════════════════════
#  Entry point
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    PomodoroApp()
