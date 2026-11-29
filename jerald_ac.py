import ctypes
import json
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk
import webbrowser
from PIL import Image, ImageDraw, ImageTk
from pynput import keyboard, mouse


APP_USER_MODEL_ID = "JeraldAC.App.1"
DEFAULT_SETTINGS = {
    "sec": "0",
    "ms": "100",
    "mode": "left",
    "hotkey": "Key.f6",
    "always_on_top": False,
}

MODIFIER_ALIAS_MAP = {
    "ctrl_l": "ctrl",
    "ctrl_r": "ctrl",
    "shift_l": "shift",
    "shift_r": "shift",
    "alt_l": "alt",
    "alt_r": "alt",
    "alt_gr": "alt",
    "cmd_l": "cmd",
    "cmd_r": "cmd",
}

US_LAYOUT_KLID = "00000409"
MAPVK_VK_TO_CHAR = 2
_US_KEYBOARD_LAYOUT: int | None = None
_LAYOUT_INIT_DONE = False


def set_windows_app_id(app_id: str) -> None:
    """Set explicit AppUserModelID so Windows displays the app icon on the taskbar."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass


def _get_us_keyboard_layout() -> int | None:
    """Load and cache the US English keyboard layout handle on Windows."""
    global _US_KEYBOARD_LAYOUT, _LAYOUT_INIT_DONE
    if _LAYOUT_INIT_DONE:
        return _US_KEYBOARD_LAYOUT
    _LAYOUT_INIT_DONE = True
    if sys.platform != "win32":
        return None
    try:
        user32 = ctypes.windll.user32
        user32.LoadKeyboardLayoutW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint]
        user32.LoadKeyboardLayoutW.restype = ctypes.c_void_p
        hkl = user32.LoadKeyboardLayoutW(US_LAYOUT_KLID, 1)
        if hkl:
            _US_KEYBOARD_LAYOUT = int(hkl)
    except Exception:
        _US_KEYBOARD_LAYOUT = None
    return _US_KEYBOARD_LAYOUT


def _vk_to_latin_char(vk: int) -> str | None:
    """Map a Windows virtual-key code to a lowercase Latin character if possible."""
    if 65 <= vk <= 90:
        return chr(vk).lower()
    if 48 <= vk <= 57:
        return chr(vk)

    if sys.platform == "win32":
        try:
            user32 = ctypes.windll.user32
            hkl = _get_us_keyboard_layout()
            if hkl:
                user32.MapVirtualKeyExW.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
                user32.MapVirtualKeyExW.restype = ctypes.c_uint
                mapped = user32.MapVirtualKeyExW(vk, MAPVK_VK_TO_CHAR, hkl)
            else:
                user32.MapVirtualKeyW.argtypes = [ctypes.c_uint, ctypes.c_uint]
                user32.MapVirtualKeyW.restype = ctypes.c_uint
                mapped = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_CHAR)

            ch_code = mapped & 0xFFFF
            if ch_code >= 32:
                ch = chr(ch_code).lower()
                if ch.isascii() and ch.isprintable():
                    return ch
        except Exception:
            pass

    return None


def get_app_dir() -> str:
    """Return directory where user-writable files (like settings.json) should live."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.abspath(os.path.dirname(__file__))


def resource_path(relative_path: str) -> str:
    """Resolve bundled or local resource path for scripts and PyInstaller builds."""
    base_path = getattr(sys, "_MEIPASS", get_app_dir())
    return os.path.join(base_path, relative_path)


def normalize_key_token(key: keyboard.Key | keyboard.KeyCode) -> str | None:
    """Normalize a pynput key into a canonical Latin-based token string."""
    if isinstance(key, keyboard.Key):
        canonical_name = MODIFIER_ALIAS_MAP.get(key.name, key.name)
        return f"Key.{canonical_name}"

    if isinstance(key, keyboard.KeyCode):
        if key.vk is not None:
            latin_from_vk = _vk_to_latin_char(key.vk)
            if latin_from_vk is not None:
                return f"Char.{latin_from_vk}"

        if key.char is not None and key.char.isprintable():
            ch = key.char.lower()
            if ch.isascii():
                return f"Char.{ch}"

        if key.vk is not None:
            return f"VK.{key.vk}"

    return None


def serialize_combo(keys: set[str]) -> str:
    """Serialize a set of key tokens into a deterministic combination string."""
    if not keys:
        return "Key.f6"

    def sort_key(token: str) -> tuple[int, str]:
        if token.startswith("Key.") and token.split(".", 1)[1] in ("ctrl", "shift", "alt", "cmd"):
            return (0, token)
        if token.startswith("Key."):
            return (1, token)
        return (2, token)

    return "+".join(sorted(keys, key=sort_key))


def format_single_token(token: str) -> str:
    """Format a single key token into a human-readable Latin label."""
    if token.startswith("Key."):
        name = token.split(".", 1)[1]
        if name.startswith("f") and name[1:].isdigit():
            return name.upper()
        if name in ("ctrl", "alt", "shift", "cmd"):
            return name.capitalize()
        return name.replace("_", " ").title()
    if token.startswith("Char."):
        ch = token.split(".", 1)[1]
        if ch.isascii():
            return ch.upper() if len(ch) == 1 else ch
        return "Key"
    if token.startswith("VK."):
        return f"VK {token.split('.', 1)[1]}"
    return "F6"


def format_key_label(hotkey_str: str) -> str:
    """Format a serialized hotkey or combination string for display."""
    parts = [p.strip() for p in hotkey_str.split("+") if p.strip()]
    if not parts:
        return "F6"
    return " + ".join(format_single_token(p) for p in parts)


def parse_combo_tokens(hotkey_str: str) -> set[str]:
    """Split a serialized hotkey string into individual key tokens."""
    tokens = {p.strip() for p in hotkey_str.split("+") if p.strip()}
    return tokens or {"Key.f6"}


class Win11IconFactory:
    """Render anti-aliased Windows 11 dark-mode radio and checkbox icons via Pillow."""

    def __init__(self) -> None:
        self._cache: dict[tuple[str, bool, bool], ImageTk.PhotoImage] = {}

    def get_radio(self, selected: bool, hovered: bool) -> ImageTk.PhotoImage:
        key = ("radio", selected, hovered)
        if key in self._cache:
            return self._cache[key]

        size = 18
        scale = 4
        s = size * scale
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        pad = 2 * scale
        if selected:
            fill_color = "#1975D2" if hovered else "#0067C0"
            draw.ellipse([pad, pad, s - pad, s - pad], fill=fill_color)
            dot_r = 4 * scale
            cx = s // 2
            draw.ellipse([cx - dot_r, cx - dot_r, cx + dot_r, cx + dot_r], fill="#FFFFFF")
        else:
            bg_color = "#323236" if hovered else "#242426"
            border_color = "#A0A0A5" if hovered else "#78787D"
            draw.ellipse(
                [pad, pad, s - pad, s - pad],
                fill=bg_color,
                outline=border_color,
                width=int(1.5 * scale),
            )

        res = img.resize((size, size), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(res)
        self._cache[key] = photo
        return photo

    def get_checkbox(self, checked: bool, hovered: bool) -> ImageTk.PhotoImage:
        key = ("checkbox", checked, hovered)
        if key in self._cache:
            return self._cache[key]

        size = 18
        scale = 4
        s = size * scale
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        pad = 2 * scale
        radius = 4 * scale
        if checked:
            fill_color = "#1975D2" if hovered else "#0067C0"
            draw.rounded_rectangle([pad, pad, s - pad, s - pad], radius=radius, fill=fill_color)
            p1 = (int(5.0 * scale), int(9.3 * scale))
            p2 = (int(7.8 * scale), int(12.2 * scale))
            p3 = (int(13.2 * scale), int(6.2 * scale))
            draw.line([p1, p2, p3], fill="#FFFFFF", width=int(1.8 * scale), joint="curve")
        else:
            bg_color = "#323236" if hovered else "#242426"
            border_color = "#A0A0A5" if hovered else "#78787D"
            draw.rounded_rectangle(
                [pad, pad, s - pad, s - pad],
                radius=radius,
                fill=bg_color,
                outline=border_color,
                width=int(1.5 * scale),
            )

        res = img.resize((size, size), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(res)
        self._cache[key] = photo
        return photo


class Win11RadioButton(tk.Frame):
    """Custom Windows 11-styled radio button with smooth anti-aliased circle indicator."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        value: str,
        variable: tk.StringVar,
        icons: Win11IconFactory,
        bg: str,
        fg: str,
        command=None,
    ) -> None:
        super().__init__(parent, bg=bg, cursor="hand2")
        self.value = value
        self.variable = variable
        self.icons = icons
        self.command = command
        self.hovered = False

        self.icon_lbl = tk.Label(self, bg=bg, bd=0, cursor="hand2")
        self.icon_lbl.pack(side=tk.LEFT, padx=(0, 8), pady=3)

        self.text_lbl = tk.Label(
            self,
            text=text,
            bg=bg,
            fg=fg,
            font=("Segoe UI", 10),
            cursor="hand2",
        )
        self.text_lbl.pack(side=tk.LEFT, pady=3)

        for widget in (self, self.icon_lbl, self.text_lbl):
            widget.bind("<Button-1>", self._on_click)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)

        self.variable.trace_add("write", lambda *_: self._refresh())
        self._refresh()

    def _on_click(self, _event: tk.Event) -> None:
        if self.variable.get() != self.value:
            self.variable.set(self.value)
        if self.command:
            self.command()

    def _on_enter(self, _event: tk.Event) -> None:
        self.hovered = True
        self._refresh()

    def _on_leave(self, _event: tk.Event) -> None:
        self.hovered = False
        self._refresh()

    def _refresh(self) -> None:
        selected = self.variable.get() == self.value
        img = self.icons.get_radio(selected=selected, hovered=self.hovered)
        self.icon_lbl.configure(image=img)


class Win11CheckBox(tk.Frame):
    """Custom Windows 11-styled checkbox with rounded corners and modern checkmark."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        variable: tk.BooleanVar,
        icons: Win11IconFactory,
        bg: str,
        fg: str,
        command=None,
    ) -> None:
        super().__init__(parent, bg=bg, cursor="hand2")
        self.variable = variable
        self.icons = icons
        self.command = command
        self.hovered = False

        self.icon_lbl = tk.Label(self, bg=bg, bd=0, cursor="hand2")
        self.icon_lbl.pack(side=tk.LEFT, padx=(0, 8), pady=2)

        self.text_lbl = tk.Label(
            self,
            text=text,
            bg=bg,
            fg=fg,
            font=("Segoe UI", 10),
            cursor="hand2",
        )
        self.text_lbl.pack(side=tk.LEFT, pady=2)

        for widget in (self, self.icon_lbl, self.text_lbl):
            widget.bind("<Button-1>", self._on_click)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)

        self.variable.trace_add("write", lambda *_: self._refresh())
        self._refresh()

    def _on_click(self, _event: tk.Event) -> None:
        self.variable.set(not bool(self.variable.get()))
        if self.command:
            self.command()

    def _on_enter(self, _event: tk.Event) -> None:
        self.hovered = True
        self._refresh()

    def _on_leave(self, _event: tk.Event) -> None:
        self.hovered = False
        self._refresh()

    def _refresh(self) -> None:
        checked = bool(self.variable.get())
        img = self.icons.get_checkbox(checked=checked, hovered=self.hovered)
        self.icon_lbl.configure(image=img)


class JeraldAC:
    # Windows 11-inspired dark palette with blue accents
    BG_MAIN = "#1C1C1C"
    BG_CARD = "#252526"
    BG_INPUT = "#2D2D30"
    BORDER_COLOR = "#383838"
    TEXT_PRIMARY = "#F3F3F3"
    TEXT_SECONDARY = "#A6A6A6"
    TEXT_SUBTLE = "#6E6E6E"
    TEXT_SUBTLE_HOVER = "#9A9A9A"
    ACCENT_BLUE = "#0067C0"
    ACCENT_BLUE_HOVER = "#1975D2"
    ACCENT_BLUE_ACTIVE = "#005A9E"
    STATUS_ON = "#6CCB5F"
    STATUS_OFF = "#FF6B6B"
    START_BUTTON_DELAY_SEC = 1.0

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("JeraldAC")
        self.root.configure(bg=self.BG_MAIN)
        self.root.resizable(False, False)

        self.settings_path = os.path.join(get_app_dir(), "settings.json")
        self.settings = self._load_settings()
        self.hotkey_str = self.settings.get("hotkey", DEFAULT_SETTINGS["hotkey"])

        self.is_running = False
        self.is_capturing_hotkey = False
        self.stop_event = threading.Event()
        self.click_thread: threading.Thread | None = None
        self.mouse_controller = mouse.Controller()
        self.tk_icon_photo: ImageTk.PhotoImage | None = None
        self.win11_icons = Win11IconFactory()

        self._state_lock = threading.Lock()
        self._held_keys: set[str] = set()
        self._capture_keys: set[str] = set()
        self._combo_triggered = False
        self._ui_refresh_pending = False

        _get_us_keyboard_layout()
        self._apply_window_icon()
        self._configure_styles()
        self._build_ui()
        self._apply_loaded_settings_to_ui()
        self._center_window(390, 665)

        # Global keyboard listener for single-key or combination hotkey toggling and rebinding
        self.kb_listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release,
        )
        self.kb_listener.daemon = True
        self.kb_listener.start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _load_settings(self) -> dict[str, object]:
        """Load saved settings from settings.json or fall back to defaults."""
        data: dict[str, object] = dict(DEFAULT_SETTINGS)
        if os.path.exists(self.settings_path):
            try:
                with open(self.settings_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    for key in ("sec", "ms", "mode", "hotkey"):
                        if key in loaded and isinstance(loaded[key], str):
                            data[key] = loaded[key]
                    if "always_on_top" in loaded and isinstance(loaded["always_on_top"], bool):
                        data["always_on_top"] = loaded["always_on_top"]
            except Exception:
                pass
        return data

    def _save_settings(self) -> None:
        """Persist current interval, mode, hotkey, and window settings to settings.json."""
        always_on_top = bool(self.always_on_top_var.get()) if hasattr(self, "always_on_top_var") else False
        payload = {
            "sec": self.sec_var.get().strip() or "0",
            "ms": self.ms_var.get().strip() or "100",
            "mode": self.mode_var.get(),
            "hotkey": getattr(self, "hotkey_str", DEFAULT_SETTINGS["hotkey"]),
            "always_on_top": always_on_top,
        }
        try:
            with open(self.settings_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception:
            pass

    def _apply_window_icon(self) -> None:
        """Apply files/jerald.ico to both the title bar and taskbar."""
        icon_path = resource_path(os.path.join("files", "jerald.ico"))
        if not os.path.exists(icon_path):
            return

        try:
            self.root.iconbitmap(default=icon_path)
            self.root.iconbitmap(icon_path)
        except tk.TclError:
            pass

        try:
            img = Image.open(icon_path)
            self.tk_icon_photo = ImageTk.PhotoImage(img)
            self.root.iconphoto(True, self.tk_icon_photo)
        except Exception:
            pass

    def _center_window(self, width: int, height: int) -> None:
        """Center the application window on the primary screen."""
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        pos_x = max(0, (screen_w - width) // 2)
        pos_y = max(0, (screen_h - height) // 2)
        self.root.geometry(f"{width}x{height}+{pos_x}+{pos_y}")

    def _configure_styles(self) -> None:
        """Configure ttk styles to match a Win11 dark theme."""
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Win11.TEntry",
            fieldbackground=self.BG_INPUT,
            foreground=self.TEXT_PRIMARY,
            insertcolor=self.TEXT_PRIMARY,
            bordercolor=self.BORDER_COLOR,
            lightcolor=self.ACCENT_BLUE,
            darkcolor=self.BORDER_COLOR,
            padding=5,
            font=("Segoe UI", 10),
        )

    def _bind_corner_link(self, widget: tk.Widget, url: str) -> None:
        """Attach click-to-open and hover hand-cursor handlers to a corner label."""
        widget.bind("<Button-1>", lambda _event, target=url: webbrowser.open(target))
        widget.bind(
            "<Enter>",
            lambda _event, lbl=widget: lbl.config(cursor="hand2", fg=self.TEXT_SUBTLE_HOVER),
        )
        widget.bind(
            "<Leave>",
            lambda _event, lbl=widget: lbl.config(cursor="", fg=self.TEXT_SUBTLE),
        )

    def _build_ui(self) -> None:
        """Construct the JeraldAC user interface."""
        outer = tk.Frame(self.root, bg=self.BG_MAIN, padx=18, pady=12)
        outer.pack(fill=tk.BOTH, expand=True)

        # Top corner links: left ("Jersey Drush") and right ("v1.0.2")
        top_links_row = tk.Frame(outer, bg=self.BG_MAIN)
        top_links_row.pack(fill=tk.X, pady=(0, 4))

        author_lbl = tk.Label(
            top_links_row,
            text="Jersey Drush",
            font=("Segoe UI", 8),
            fg=self.TEXT_SUBTLE,
            bg=self.BG_MAIN,
            anchor="nw",
        )
        author_lbl.pack(side=tk.LEFT)
        self._bind_corner_link(author_lbl, "https://github.com/jerseydrush")

        version_lbl = tk.Label(
            top_links_row,
            text="v1.0.2",
            font=("Segoe UI", 8),
            fg=self.TEXT_SUBTLE,
            bg=self.BG_MAIN,
            anchor="ne",
        )
        version_lbl.pack(side=tk.RIGHT)
        self._bind_corner_link(version_lbl, "https://github.com/jerseydrush/JeraldAC/releases")

        # Centered banner image above controls
        img_container = tk.Frame(outer, bg=self.BG_MAIN)
        img_container.pack(fill=tk.X, pady=(0, 12))

        self.banner_photo = self._load_banner_image(max_w=160, max_h=120)
        if self.banner_photo is not None:
            img_label = tk.Label(img_container, image=self.banner_photo, bg=self.BG_MAIN)
            img_label.pack(anchor="center")
        else:
            fallback_label = tk.Label(
                img_container,
                text="JeraldAC",
                bg=self.BG_CARD,
                fg=self.TEXT_PRIMARY,
                font=("Segoe UI Semibold", 16),
                width=14,
                height=3,
            )
            fallback_label.pack(anchor="center")

        # Title & Status card
        header_card = tk.Frame(
            outer,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
            padx=14,
            pady=10,
        )
        header_card.pack(fill=tk.X, pady=(0, 10))

        title_lbl = tk.Label(
            header_card,
            text="JeraldAC",
            bg=self.BG_CARD,
            fg=self.TEXT_PRIMARY,
            font=("Segoe UI Semibold", 13),
        )
        title_lbl.pack(side=tk.LEFT)

        self.status_var = tk.StringVar(value="STOPPED")
        self.status_lbl = tk.Label(
            header_card,
            textvariable=self.status_var,
            bg=self.BG_CARD,
            fg=self.STATUS_OFF,
            font=("Segoe UI Semibold", 10),
        )
        self.status_lbl.pack(side=tk.RIGHT)

        # Compact hotkey configuration card
        hotkey_card = tk.Frame(
            outer,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
            padx=12,
            pady=5,
        )
        hotkey_card.pack(fill=tk.X, pady=(0, 10))

        hotkey_row = tk.Frame(hotkey_card, bg=self.BG_CARD)
        hotkey_row.pack(fill=tk.X)

        tk.Label(
            hotkey_row,
            text="Hotkey:",
            bg=self.BG_CARD,
            fg=self.TEXT_SECONDARY,
            font=("Segoe UI", 9),
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.hotkey_label_var = tk.StringVar(value="F6")
        tk.Label(
            hotkey_row,
            textvariable=self.hotkey_label_var,
            bg=self.BG_INPUT,
            fg=self.TEXT_PRIMARY,
            font=("Segoe UI Semibold", 9),
            padx=8,
            pady=2,
        ).pack(side=tk.LEFT)

        self.bind_btn = tk.Button(
            hotkey_row,
            text="Change Key",
            command=self.start_hotkey_capture,
            bg=self.ACCENT_BLUE,
            fg="#FFFFFF",
            activebackground=self.ACCENT_BLUE_ACTIVE,
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            bd=0,
            cursor="hand2",
            font=("Segoe UI Semibold", 9),
            padx=10,
            pady=2,
        )
        self.bind_btn.pack(side=tk.RIGHT)

        # Click interval settings card
        interval_card = tk.Frame(
            outer,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        interval_card.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            interval_card,
            text="Click Interval",
            bg=self.BG_CARD,
            fg=self.TEXT_SECONDARY,
            font=("Segoe UI", 9),
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 6))

        self.sec_var = tk.StringVar(value="0")
        self.ms_var = tk.StringVar(value="100")

        sec_entry = ttk.Entry(
            interval_card,
            textvariable=self.sec_var,
            width=8,
            style="Win11.TEntry",
            justify="center",
        )
        sec_entry.grid(row=1, column=0, padx=(0, 6))
        tk.Label(
            interval_card,
            text="sec",
            bg=self.BG_CARD,
            fg=self.TEXT_PRIMARY,
            font=("Segoe UI", 10),
        ).grid(row=1, column=1, padx=(0, 16), sticky="w")

        ms_entry = ttk.Entry(
            interval_card,
            textvariable=self.ms_var,
            width=8,
            style="Win11.TEntry",
            justify="center",
        )
        ms_entry.grid(row=1, column=2, padx=(0, 6))
        tk.Label(
            interval_card,
            text="ms",
            bg=self.BG_CARD,
            fg=self.TEXT_PRIMARY,
            font=("Segoe UI", 10),
        ).grid(row=1, column=3, sticky="w")

        # Mouse button mode selection card
        mode_card = tk.Frame(
            outer,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
            padx=14,
            pady=10,
        )
        mode_card.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            mode_card,
            text="Mouse Button Mode",
            bg=self.BG_CARD,
            fg=self.TEXT_SECONDARY,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(0, 4))

        self.mode_var = tk.StringVar(value="left")
        modes = [
            ("Left Click Only (LMB)", "left"),
            ("Right Click Only (RMB)", "right"),
            ("Both Simultaneously (LMB + RMB)", "both"),
        ]
        for label_text, mode_val in modes:
            rb = Win11RadioButton(
                mode_card,
                text=label_text,
                value=mode_val,
                variable=self.mode_var,
                icons=self.win11_icons,
                bg=self.BG_CARD,
                fg=self.TEXT_PRIMARY,
                command=self._save_settings,
            )
            rb.pack(anchor="w")

        # Window behavior card (Always on Top)
        window_card = tk.Frame(
            outer,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER_COLOR,
            highlightthickness=1,
            padx=14,
            pady=8,
        )
        window_card.pack(fill=tk.X, pady=(0, 12))

        self.always_on_top_var = tk.BooleanVar(value=False)
        topmost_cb = Win11CheckBox(
            window_card,
            text="Always on Top",
            variable=self.always_on_top_var,
            icons=self.win11_icons,
            bg=self.BG_CARD,
            fg=self.TEXT_PRIMARY,
            command=self._on_always_on_top_toggle,
        )
        topmost_cb.pack(anchor="w")

        # Save settings whenever interval fields change
        self.sec_var.trace_add("write", lambda *_: self._save_settings())
        self.ms_var.trace_add("write", lambda *_: self._save_settings())

        # Large Win11-style blue action button
        self.toggle_btn = tk.Button(
            outer,
            text="Start Clicking",
            command=self._on_start_button_click,
            bg=self.ACCENT_BLUE,
            fg="#FFFFFF",
            activebackground=self.ACCENT_BLUE_ACTIVE,
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            bd=0,
            cursor="hand2",
            font=("Segoe UI Semibold", 11),
            pady=15,
        )
        self.toggle_btn.pack(fill=tk.X)
        self.toggle_btn.bind("<Enter>", self._on_btn_enter)
        self.toggle_btn.bind("<Leave>", self._on_btn_leave)

    def _apply_always_on_top(self, enabled: bool) -> None:
        """Keep the window above all other windows when enabled."""
        try:
            self.root.attributes("-topmost", bool(enabled))
        except tk.TclError:
            pass

    def _on_always_on_top_toggle(self) -> None:
        """Apply Always on Top state and save settings."""
        self._apply_always_on_top(bool(self.always_on_top_var.get()))
        self._save_settings()

    def _apply_loaded_settings_to_ui(self) -> None:
        """Populate UI controls with loaded settings values."""
        self.hotkey_str = str(self.settings.get("hotkey", DEFAULT_SETTINGS["hotkey"]))
        self.sec_var.set(str(self.settings.get("sec", "0")))
        self.ms_var.set(str(self.settings.get("ms", "100")))

        mode = str(self.settings.get("mode", "left"))
        if mode not in ("left", "right", "both"):
            mode = "left"
        self.mode_var.set(mode)

        topmost = bool(self.settings.get("always_on_top", False))
        self.always_on_top_var.set(topmost)
        self._apply_always_on_top(topmost)

        self._refresh_hotkey_labels()

    def _schedule_hotkey_label_refresh(self) -> None:
        """Coalesce UI label updates from the listener thread to avoid flooding Tk."""
        with self._state_lock:
            if self._ui_refresh_pending:
                return
            self._ui_refresh_pending = True

        try:
            self.root.after(0, self._flush_hotkey_label_refresh)
        except Exception:
            with self._state_lock:
                self._ui_refresh_pending = False

    def _flush_hotkey_label_refresh(self) -> None:
        """Run queued hotkey label refresh on the main Tk thread."""
        with self._state_lock:
            self._ui_refresh_pending = False
        self._refresh_hotkey_labels()

    def _refresh_hotkey_labels(self) -> None:
        """Update status and action button text to reflect the active hotkey or combination."""
        with self._state_lock:
            capturing = self.is_capturing_hotkey
            live_combo = serialize_combo(self._capture_keys) if self._capture_keys else "Press key/combo..."

        key_text = live_combo if capturing else format_key_label(self.hotkey_str)
        self.hotkey_label_var.set(key_text)

        display_key = format_key_label(self.hotkey_str)
        if self.is_running:
            self.status_var.set(f"RUNNING ({display_key})")
            self.toggle_btn.configure(text=f"Stop Clicking ({display_key})")
        else:
            self.status_var.set(f"STOPPED ({display_key})")
            self.toggle_btn.configure(text=f"Start Clicking ({display_key})")

    def _load_banner_image(self, max_w: int, max_h: int) -> ImageTk.PhotoImage | None:
        """Load and scale files/jerald.png while preserving aspect ratio."""
        img_path = resource_path(os.path.join("files", "jerald.png"))
        if not os.path.exists(img_path):
            return None
        try:
            img = Image.open(img_path)
            img.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
            return ImageTk.PhotoImage(img)
        except Exception:
            return None

    def _on_btn_enter(self, _event: tk.Event) -> None:
        if not self.is_running:
            self.toggle_btn.configure(bg=self.ACCENT_BLUE_HOVER)

    def _on_btn_leave(self, _event: tk.Event) -> None:
        if not self.is_running:
            self.toggle_btn.configure(bg=self.ACCENT_BLUE)

    def start_hotkey_capture(self) -> None:
        """Enter hotkey capture mode for a single key or key combination."""
        if self.is_running:
            self.stop_clicking()
        with self._state_lock:
            self.is_capturing_hotkey = True
            self._capture_keys.clear()
            self._held_keys.clear()
            self._combo_triggered = False
            self._ui_refresh_pending = False
        self.bind_btn.configure(text="Waiting...", bg=self.ACCENT_BLUE_ACTIVE)
        self._refresh_hotkey_labels()

    def _finish_hotkey_capture(self, captured_combo_str: str) -> None:
        """Save newly captured key/combination and exit capture mode."""
        with self._state_lock:
            self.hotkey_str = captured_combo_str
            self.is_capturing_hotkey = False
            self._capture_keys.clear()
            self._combo_triggered = False
            self._ui_refresh_pending = False
        self.bind_btn.configure(text="Change Key", bg=self.ACCENT_BLUE)
        self._save_settings()
        self._refresh_hotkey_labels()

    def _get_interval_seconds(self) -> float:
        """Parse seconds and milliseconds inputs into a safe delay in seconds."""
        try:
            sec = max(0.0, float(self.sec_var.get().strip() or "0"))
        except ValueError:
            sec = 0.0
        try:
            ms = max(0.0, float(self.ms_var.get().strip() or "0"))
        except ValueError:
            ms = 0.0

        total = sec + (ms / 1000.0)
        return max(0.005, total)

    def _on_key_press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        """Track held keys, capture combinations, or toggle clicking when matched."""
        token = normalize_key_token(key)
        if token is None:
            return

        should_toggle = False
        should_refresh_capture = False

        with self._state_lock:
            was_held = token in self._held_keys
            self._held_keys.add(token)

            if self.is_capturing_hotkey:
                if token not in self._capture_keys:
                    self._capture_keys.add(token)
                    should_refresh_capture = True
            else:
                required = parse_combo_tokens(self.hotkey_str)
                if not was_held and required.issubset(self._held_keys) and not self._combo_triggered:
                    self._combo_triggered = True
                    should_toggle = True

        if should_refresh_capture:
            self._schedule_hotkey_label_refresh()
        elif should_toggle:
            try:
                self.root.after(0, self.toggle_clicking)
            except Exception:
                pass

    def _on_key_release(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        """Finalize captured key combination when keys are released."""
        token = normalize_key_token(key)

        combo_to_save: str | None = None
        with self._state_lock:
            if token is not None:
                self._held_keys.discard(token)

            required = parse_combo_tokens(self.hotkey_str)
            if not required.issubset(self._held_keys):
                self._combo_triggered = False

            if self.is_capturing_hotkey and self._capture_keys and not self._held_keys:
                combo_to_save = serialize_combo(self._capture_keys)

        if combo_to_save is not None:
            try:
                self.root.after(0, lambda s=combo_to_save: self._finish_hotkey_capture(s))
            except Exception:
                pass

    def _on_start_button_click(self) -> None:
        """Handle clicks on the Start/Stop button with a 1-second startup delay."""
        if self.is_running:
            self.stop_clicking()
        else:
            self.start_clicking(initial_delay=self.START_BUTTON_DELAY_SEC)

    def toggle_clicking(self) -> None:
        """Switch between active and stopped autoclicker states."""
        if self.is_running:
            self.stop_clicking()
        else:
            self.start_clicking(initial_delay=0.0)

    def start_clicking(self, initial_delay: float = 0.0) -> None:
        """Start the background autoclicker loop."""
        if self.is_running or self.is_capturing_hotkey:
            return

        self._save_settings()
        delay = self._get_interval_seconds()
        mode = self.mode_var.get()

        self.is_running = True
        self.stop_event.clear()
        self.status_lbl.configure(fg=self.STATUS_ON)
        self.toggle_btn.configure(bg=self.ACCENT_BLUE_ACTIVE)
        self._refresh_hotkey_labels()

        self.click_thread = threading.Thread(
            target=self._click_loop,
            args=(delay, mode, initial_delay),
            daemon=True,
        )
        self.click_thread.start()

    def stop_clicking(self) -> None:
        """Stop the background autoclicker loop."""
        self.is_running = False
        self.stop_event.set()
        self.status_lbl.configure(fg=self.STATUS_OFF)
        self.toggle_btn.configure(bg=self.ACCENT_BLUE)
        self._refresh_hotkey_labels()

    def _click_loop(self, delay: float, mode: str, initial_delay: float = 0.0) -> None:
        """Execute mouse clicks at the configured interval after an optional initial delay."""
        if initial_delay > 0.0 and self.stop_event.wait(initial_delay):
            return

        while not self.stop_event.is_set():
            if mode == "left":
                self.mouse_controller.click(mouse.Button.left, 1)
            elif mode == "right":
                self.mouse_controller.click(mouse.Button.right, 1)
            elif mode == "both":
                self.mouse_controller.press(mouse.Button.left)
                self.mouse_controller.press(mouse.Button.right)
                self.mouse_controller.release(mouse.Button.left)
                self.mouse_controller.release(mouse.Button.right)

            if self.stop_event.wait(delay):
                break

    def _on_close(self) -> None:
        """Save settings and clean up threads and listeners before exiting."""
        self._save_settings()
        self.stop_clicking()
        try:
            self.kb_listener.stop()
        except Exception:
            pass
        self.root.destroy()


def main() -> None:
    set_windows_app_id(APP_USER_MODEL_ID)
    root = tk.Tk()
    JeraldAC(root)
    root.mainloop()


if __name__ == "__main__":
    main()