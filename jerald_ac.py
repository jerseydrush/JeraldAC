import ctypes
import json
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk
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


def set_windows_app_id(app_id: str) -> None:
    """Set explicit AppUserModelID so Windows displays the app icon on the taskbar."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass


def get_app_dir() -> str:
    """Return directory where user-writable files (like settings.json) should live."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.abspath(os.path.dirname(__file__))


def resource_path(relative_path: str) -> str:
    """Resolve bundled or local resource path for scripts and PyInstaller builds."""
    base_path = getattr(sys, "_MEIPASS", get_app_dir())
    return os.path.join(base_path, relative_path)


def serialize_key(key: keyboard.Key | keyboard.KeyCode) -> str:
    """Convert a pynput key object into a storable string representation."""
    if isinstance(key, keyboard.Key):
        return f"Key.{key.name}"
    if isinstance(key, keyboard.KeyCode):
        if key.char is not None and key.char.isprintable():
            return f"Char.{key.char.lower()}"
        if key.vk is not None:
            return f"VK.{key.vk}"
    return "Key.f6"


def format_key_label(key_str: str) -> str:
    """Format a serialized key string into a clean human-readable label."""
    if key_str.startswith("Key."):
        name = key_str.split(".", 1)[1]
        if name.startswith("f") and name[1:].isdigit():
            return name.upper()
        return name.replace("_", " ").title()
    if key_str.startswith("Char."):
        ch = key_str.split(".", 1)[1]
        return ch.upper() if len(ch) == 1 else ch
    if key_str.startswith("VK."):
        return f"VK {key_str.split('.', 1)[1]}"
    return "F6"


def key_matches_serialized(key: keyboard.Key | keyboard.KeyCode, target_str: str) -> bool:
    """Check whether an incoming pynput key event matches the configured hotkey."""
    if target_str.startswith("Key."):
        expected_name = target_str.split(".", 1)[1]
        return isinstance(key, keyboard.Key) and key.name == expected_name

    if target_str.startswith("Char."):
        expected_char = target_str.split(".", 1)[1].lower()
        if isinstance(key, keyboard.KeyCode) and key.char is not None:
            return key.char.lower() == expected_char
        return False

    if target_str.startswith("VK."):
        try:
            expected_vk = int(target_str.split(".", 1)[1])
        except ValueError:
            return False
        return isinstance(key, keyboard.KeyCode) and key.vk == expected_vk

    return False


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
            # Crisp Win11 checkmark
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
    ACCENT_BLUE = "#0067C0"
    ACCENT_BLUE_HOVER = "#1975D2"
    ACCENT_BLUE_ACTIVE = "#005A9E"
    STATUS_ON = "#6CCB5F"
    STATUS_OFF = "#FF6B6B"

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

        self._apply_window_icon()
        self._configure_styles()
        self._build_ui()
        self._apply_loaded_settings_to_ui()
        self._center_window(390, 645)

        # Global keyboard listener for hotkey toggling and rebinding
        self.kb_listener = keyboard.Listener(on_press=self._on_key_press)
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

        # Additional Tk iconphoto fallback for reliable window/taskbar rendering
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

    def _build_ui(self) -> None:
        """Construct the JeraldAC user interface."""
        outer = tk.Frame(self.root, bg=self.BG_MAIN, padx=18, pady=16)
        outer.pack(fill=tk.BOTH, expand=True)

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
            command=self.toggle_clicking,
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

    def _refresh_hotkey_labels(self) -> None:
        """Update status and action button text to reflect the active hotkey."""
        key_text = "Press any key..." if self.is_capturing_hotkey else format_key_label(self.hotkey_str)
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
        """Enter hotkey capture mode so the next pressed key becomes the toggle key."""
        if self.is_running:
            self.stop_clicking()
        self.is_capturing_hotkey = True
        self.bind_btn.configure(text="Waiting...", bg=self.ACCENT_BLUE_ACTIVE)
        self._refresh_hotkey_labels()

    def _finish_hotkey_capture(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        """Save newly captured key as the toggle hotkey and exit capture mode."""
        self.hotkey_str = serialize_key(key)
        self.is_capturing_hotkey = False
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
        # Keep a tiny minimum delay so the UI and hotkey thread remain responsive
        return max(0.005, total)

    def _on_key_press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        """Handle hotkey rebinding or toggle autoclicking on the configured hotkey."""
        if self.is_capturing_hotkey:
            self.root.after(0, lambda k=key: self._finish_hotkey_capture(k))
            return

        if key_matches_serialized(key, self.hotkey_str):
            self.root.after(0, self.toggle_clicking)

    def toggle_clicking(self) -> None:
        """Switch between active and stopped autoclicker states."""
        if self.is_running:
            self.stop_clicking()
        else:
            self.start_clicking()

    def start_clicking(self) -> None:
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
            args=(delay, mode),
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

    def _click_loop(self, delay: float, mode: str) -> None:
        """Execute mouse clicks at the configured interval."""
        while not self.stop_event.is_set():
            if mode == "left":
                self.mouse_controller.click(mouse.Button.left, 1)
            elif mode == "right":
                self.mouse_controller.click(mouse.Button.right, 1)
            elif mode == "both":
                # Press both buttons as close together as possible, then release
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