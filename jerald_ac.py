import ctypes
import json
import os
import random
import queue
from datetime import date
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
    "duration_sec": "0",
    "duration_ms": "50",
    "mode": "left",
    "input_mode": "mouse",
    "keyboard_key": "Key.space",
    "hotkey": "Key.f6",
    "always_on_top": False,
    "disable_hotkey_suppression": False,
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


def normalize_key_token(key: keyboard.Key | keyboard.KeyCode | None) -> str | None:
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

    return "+".join(sorted(keys, key=sort_key_token))


def sort_key_token(token: str) -> tuple[int, str]:
    """Order modifiers before other named keys and character keys."""
    if token.startswith("Key.") and token.split(".", 1)[1] in ("ctrl", "shift", "alt", "cmd"):
        return (0, token)
    if token.startswith("Key."):
        return (1, token)
    return (2, token)


def format_key_tokens(tokens: list[str] | set[str]) -> str:
    """Format multiple selected key tokens as a readable key combination."""
    if not tokens:
        return "Space"
    return " + ".join(format_single_token(token) for token in sorted(tokens, key=sort_key_token))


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


def key_from_token(token: str) -> keyboard.Key | keyboard.KeyCode | None:
    """Convert a normalized key token into a pynput key value."""
    if token.startswith("Key."):
        try:
            return keyboard.Key[token.split(".", 1)[1]]
        except KeyError:
            return None

    if token.startswith("Char."):
        char = token.split(".", 1)[1]
        if len(char) == 1:
            return keyboard.KeyCode.from_char(char)
        return None

    if token.startswith("VK."):
        try:
            return keyboard.KeyCode.from_vk(int(token.split(".", 1)[1]))
        except ValueError:
            return None

    return None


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
    SHADOW_RESTORE_DELAY_MS = 200

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.withdraw()
        self.root.title("JeraldAC")
        self.root.configure(bg=self.BG_MAIN)
        self.root.resizable(False, False)

        self.settings_path = os.path.join(get_app_dir(), "settings.json")
        self.settings = self._load_settings()
        self.hotkey_str: str = str(self.settings.get("hotkey", DEFAULT_SETTINGS["hotkey"]))

        self.point = self.settings.get("point")
        self.picker = None
        self.snow = None
        self.snow_restore_id = None
        self.is_running = False
        self.is_capturing_hotkey = False
        self.is_capturing_click_key = False
        self.click_key_tokens = self._load_click_key_tokens()
        self._click_key_capture: set[str] = set()
        self._scroll_target_y = 0.0
        self._scroll_animation_id: str | None = None
        self._scrollbar_first = 0.0
        self._scrollbar_last = 1.0
        self._scrollbar_thumb_top = 0.0
        self._scrollbar_thumb_height = 0.0
        self._scrollbar_drag_offset: float | None = None
        self._scrollbar_hovered = False
        self._shadow_overlay_rows: list[tk.Toplevel] = []
        self._shadow_geometry: tuple[int, int, int, int] | None = None
        self._shadow_height = 0
        self._shadow_restore_after_id: str | None = None
        self._shadow_restore_pending = False
        self._footer_shadow_visible = False
        self.stop_event = threading.Event()
        self.click_thread: threading.Thread | None = None
        self.mouse_controller = mouse.Controller()
        self.keyboard_controller = keyboard.Controller()
        self.tk_icon_photo: ImageTk.PhotoImage | None = None
        self.win11_icons = Win11IconFactory()

        self._state_lock = threading.Lock()
        self._held_keys: set[str] = set()
        self._generated_key_tokens: set[str] = set()
        self._capture_keys: set[str] = set()
        self._combo_triggered = False
        self._ui_refresh_pending = False

        _get_us_keyboard_layout()
        self._apply_window_icon()
        self._configure_styles()
        self._build_ui()
        self._apply_loaded_settings_to_ui()
        self._center_window(390, 650)

        self.root.bind("<MouseWheel>", self._on_mousewheel)
        self.root.bind("<Button-4>", lambda event: self._on_mousewheel(event, -1))
        self.root.bind("<Button-5>", lambda event: self._on_mousewheel(event, 1))
        self.root.bind("<Configure>", self._on_root_configure)
        self.root.bind("<Map>", self._on_root_map)
        self.root.bind("<Unmap>", self._on_root_unmap)
        self.root.after_idle(
            lambda: self._on_scrollbar_update(*self.content_canvas.yview())
        )

        # Global keyboard listener for single-key or combination hotkey toggling and rebinding
        self._physical_keys = {}
        self._suppressed_keys = set()
        self._toggle_requests = queue.SimpleQueue()
        if sys.platform == "win32":
            self._special_keys = {key.value.vk: key for key in keyboard.Key}
            self.root.after(10, self._drain_toggles)
        self.kb_listener = keyboard.Listener(
            win32_event_filter=self._filter_hotkey,
            on_press=self._on_key_press,
            on_release=self._on_key_release,
        )
        self.kb_listener.daemon = True
        self.kb_listener.start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.deiconify()

    def _load_settings(self) -> dict[str, object]:
        """Load saved settings from settings.json or fall back to defaults."""
        data: dict[str, object] = dict(DEFAULT_SETTINGS)
        if os.path.exists(self.settings_path):
            try:
                with open(self.settings_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    point = loaded.get("point")
                    if (isinstance(point, list) and len(point) == 2
                            and all(type(v) is int and -2**31 <= v < 2**31 for v in point)):
                        data["point"] = tuple(point)
                    for key in (
                        "sec",
                        "ms",
                        "duration_sec",
                        "duration_ms",
                        "mode",
                        "input_mode",
                        "hotkey",
                    ):
                        if key in loaded and isinstance(loaded[key], str):
                            data[key] = loaded[key]
                    if "keyboard_key" in loaded and isinstance(loaded["keyboard_key"], str):
                        data["keyboard_key"] = loaded["keyboard_key"]
                    if "keyboard_keys" in loaded and isinstance(loaded["keyboard_keys"], list):
                        data["keyboard_keys"] = [
                            token for token in loaded["keyboard_keys"] if isinstance(token, str)
                        ]
                    if "input_mode" not in loaded:
                        legacy_mode = str(loaded.get("mode", "left"))
                        legacy_keyboard_with_mouse = loaded.get("keyboard_with_mouse") is True
                        if legacy_mode == "keyboard":
                            data["input_mode"] = "keyboard"
                            data["mode"] = "left"
                        elif legacy_keyboard_with_mouse:
                            data["input_mode"] = "combined"
                    for key in ("always_on_top", "disable_hotkey_suppression"):
                        if isinstance(loaded.get(key), bool):
                            data[key] = loaded[key]
            except Exception:
                pass
        return data

    def _load_click_key_tokens(self) -> list[str]:
        """Load valid keyboard click targets, preserving old single-key settings."""
        saved = self.settings.get("keyboard_keys")
        if isinstance(saved, list):
            tokens = [token for token in saved if isinstance(token, str) and key_from_token(token) is not None]
        else:
            legacy_key = str(self.settings.get("keyboard_key", DEFAULT_SETTINGS["keyboard_key"]))
            tokens = [legacy_key] if key_from_token(legacy_key) is not None else []

        return list(dict.fromkeys(tokens)) or [str(DEFAULT_SETTINGS["keyboard_key"])]

    def _save_settings(self) -> None:
        """Persist timing, input mode, keyboard targets, hotkeys, and window settings."""
        always_on_top = bool(self.always_on_top_var.get()) if hasattr(self, "always_on_top_var") else False
        payload = {
            "sec": self.sec_var.get().strip() or "0",
            "ms": self.ms_var.get().strip() or "100",
            "duration_sec": self.duration_sec_var.get().strip() or "0",
            "duration_ms": self.duration_ms_var.get().strip() or "0",
            "point": self.point,
            "mode": self.mode_var.get(),
            "input_mode": self.input_mode_var.get(),
            "keyboard_key": self.click_key_tokens[0],
            "keyboard_keys": self.click_key_tokens,
            "hotkey": getattr(self, "hotkey_str", DEFAULT_SETTINGS["hotkey"]),
            "always_on_top": always_on_top,
            "disable_hotkey_suppression": self.disable_suppression,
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
        width = min(width, screen_w)
        height = min(height, screen_h)
        pos_x = max(0, (screen_w - width) // 2)
        pos_y = max(0, (screen_h - height) // 2)
        self.root.geometry(f"{width}x{height}+{pos_x}+{pos_y}")

    def _update_scroll_region(self, _event: tk.Event | None = None) -> None:
        """Refresh the scrollable content bounds after layout changes."""
        self.content_canvas.configure(scrollregion=self.content_canvas.bbox("all"))

    def _resize_scroll_content(self, event: tk.Event) -> None:
        """Keep the scrollable content fitted to the available canvas width."""
        self.content_canvas.itemconfigure(self.content_window, width=event.width)

    def _on_mousewheel(self, event: tk.Event, direction: int | None = None) -> str:
        """Smoothly scroll the settings area using the mouse wheel."""
        delta = direction * 72 if direction is not None else -event.delta * 0.6
        bounds = self.content_canvas.bbox("all")
        if bounds is None:
            return "break"

        content_height = bounds[3] - bounds[1]
        max_scroll = max(0, content_height - self.content_canvas.winfo_height())
        current_target = (
            self._scroll_target_y
            if self._scroll_animation_id is not None
            else self.content_canvas.canvasy(0)
        )
        self._scroll_target_y = min(max(current_target + delta, 0), max_scroll)
        if self._scroll_animation_id is None:
            self._scroll_animation_id = self.root.after(12, self._animate_scroll)
        return "break"

    def _animate_scroll(self) -> None:
        """Ease the canvas toward its requested scroll position."""
        bounds = self.content_canvas.bbox("all")
        if bounds is None:
            self._scroll_animation_id = None
            return

        content_height = max(1, bounds[3] - bounds[1])
        max_scroll = max(0, content_height - self.content_canvas.winfo_height())
        self._scroll_target_y = min(max(self._scroll_target_y, 0), max_scroll)
        current = self.content_canvas.canvasy(0)
        distance = self._scroll_target_y - current
        if abs(distance) < 1:
            self.content_canvas.yview_moveto(self._scroll_target_y / content_height)
            self._scroll_animation_id = None
            return

        next_position = current + distance * 0.35
        self.content_canvas.yview_moveto(next_position / content_height)
        self._scroll_animation_id = self.root.after(12, self._animate_scroll)

    def _on_scrollbar_update(self, first: float | str, last: float | str) -> None:
        """Update the custom scrollbar and the footer fade as the canvas scrolls."""
        self._scrollbar_first = float(first)
        self._scrollbar_last = float(last)
        self._draw_scrollbar()
        self._set_footer_shadow(self._scrollbar_last < 0.999)

    def _draw_scrollbar(self, _event: tk.Event | None = None) -> None:
        """Draw a visible rounded thumb in the app's dark Windows-style palette."""
        canvas = self.scrollbar_canvas
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = canvas.winfo_height()
        if height <= 8:
            return

        track_top = 4.0
        track_bottom = float(height - 4)
        track_height = track_bottom - track_top
        view_fraction = min(1.0, max(0.0, self._scrollbar_last - self._scrollbar_first))
        thumb_height = min(track_height, max(36.0, track_height * view_fraction))
        thumb_travel = track_height - thumb_height
        scroll_travel = max(0.0, 1.0 - view_fraction)
        position = (
            self._scrollbar_first / scroll_travel * thumb_travel
            if scroll_travel > 0.0
            else 0.0
        )
        self._scrollbar_thumb_top = track_top + min(thumb_travel, max(0.0, position))
        self._scrollbar_thumb_height = thumb_height

        center_x = width / 2
        canvas.create_line(
            center_x,
            track_top,
            center_x,
            track_bottom,
            fill="#343436",
            width=2,
            capstyle=tk.ROUND,
        )

        thumb_color = (
            self.ACCENT_BLUE
            if self._scrollbar_drag_offset is not None
            else "#858589" if self._scrollbar_hovered else "#626267"
        )
        inset = 4
        left, right = inset, width - inset
        radius = min((right - left) / 2, thumb_height / 2)
        top = self._scrollbar_thumb_top
        bottom = top + thumb_height
        if thumb_height <= 2 * radius:
            canvas.create_oval(left, top, right, bottom, fill=thumb_color, outline="")
        else:
            canvas.create_rectangle(
                left,
                top + radius,
                right,
                bottom - radius,
                fill=thumb_color,
                outline="",
            )
            canvas.create_oval(left, top, right, top + 2 * radius, fill=thumb_color, outline="")
            canvas.create_oval(left, bottom - 2 * radius, right, bottom, fill=thumb_color, outline="")

    def _move_scrollbar_thumb(self, pointer_y: float, drag_offset: float) -> None:
        track_top = 4.0
        track_bottom = float(max(4, self.scrollbar_canvas.winfo_height() - 4))
        thumb_travel = max(0.0, track_bottom - track_top - self._scrollbar_thumb_height)
        scroll_travel = max(0.0, 1.0 - (self._scrollbar_last - self._scrollbar_first))
        if thumb_travel == 0.0 or scroll_travel == 0.0:
            return

        thumb_top = min(
            track_top + thumb_travel,
            max(track_top, pointer_y - drag_offset),
        )
        fraction = ((thumb_top - track_top) / thumb_travel) * scroll_travel
        self.content_canvas.yview_moveto(fraction)

    def _on_scrollbar_press(self, event: tk.Event) -> str:
        if self._scroll_animation_id is not None:
            self.root.after_cancel(self._scroll_animation_id)
            self._scroll_animation_id = None
        self._scroll_target_y = self.content_canvas.canvasy(0)

        if self._scrollbar_thumb_top <= event.y <= (
            self._scrollbar_thumb_top + self._scrollbar_thumb_height
        ):
            self._scrollbar_drag_offset = event.y - self._scrollbar_thumb_top
        else:
            self._scrollbar_drag_offset = self._scrollbar_thumb_height / 2
            self._move_scrollbar_thumb(event.y, self._scrollbar_drag_offset)
        self._draw_scrollbar()
        return "break"

    def _on_scrollbar_motion(self, event: tk.Event) -> str:
        if self._scrollbar_drag_offset is not None:
            self._move_scrollbar_thumb(event.y, self._scrollbar_drag_offset)
        return "break"

    def _on_scrollbar_release(self, _event: tk.Event) -> None:
        self._scrollbar_drag_offset = None
        self._scroll_target_y = self.content_canvas.canvasy(0)
        self._draw_scrollbar()

    def _on_scrollbar_enter(self, _event: tk.Event) -> None:
        self._scrollbar_hovered = True
        self._draw_scrollbar()

    def _on_scrollbar_leave(self, _event: tk.Event) -> None:
        self._scrollbar_hovered = False
        self._draw_scrollbar()

    def _check_season(self):
        if date.today().month in (12, 1, 2):
            self.snow_btn.pack(side=tk.RIGHT, padx=6)
        else:
            self.snow_btn.pack_forget()
            if self.snow:
                self._toggle_snow()
        self.root.after(60000, self._check_season)

    def _toggle_snow(self):
        if self.snow:
            self.root.after_cancel(self.snow_timer)
            if self.snow_restore_id is not None:
                self.root.after_cancel(self.snow_restore_id)
                self.snow_restore_id = None
            self.snow.destroy()
            self.snow = None
        else:
            self.snow = self._create_overlay()
            key = "#010203"
            self.snow.attributes("-transparentcolor", key)
            self.snow.attributes("-alpha", 0.85)
            self.field = tk.Canvas(self.snow, bg=key, highlightthickness=0)
            self.field.pack(fill="both", expand=True)
            self.snow.geometry(f"{self.root.winfo_width()}x{self.root.winfo_height()}")
            self.flakes = []
            for _ in range(45):
                x = random.randrange(self.root.winfo_width())
                y = random.randrange(self.root.winfo_height())
                size = random.choice((2, 3, 4))
                item = self.field.create_oval(x, y, x+size, y+size, fill="white", outline="")
                self.flakes.append((item, size * random.uniform(0.35, 0.7)))
            self.snow.deiconify()
            self._restore_snow()
            self._animate_snow()
        self.snow_btn.configure(bg=self.ACCENT_BLUE if self.snow else self.BG_MAIN)
        for row in self._shadow_overlay_rows:
            row.configure(bg="white" if self.snow else self.BG_MAIN)

    def _position_snow(self):
        r = self.root
        x, y = r.winfo_rootx(), r.winfo_rooty()
        w, h = r.winfo_width(), r.winfo_height()
        if not self.snow.winfo_ismapped():
            self.snow.deiconify()
        if (self.snow.winfo_rootx(), self.snow.winfo_rooty(),
                self.snow.winfo_width(), self.snow.winfo_height()) != (x, y, w, h):
            self._position_overlay(self.snow, x, y, w, h)

    def _restore_snow(self):
        self.snow_restore_id = None
        if self.snow and self.root.state() == "normal":
            self._position_snow()
            self.snow.lift(self.root)
            # Tk can recreate the native window on restore, losing its styles.
            self._make_click_through(self.snow)
            self.field.event_generate("<Expose>")

    def _schedule_snow_restore(self):
        if self.snow_restore_id is not None:
            self.root.after_cancel(self.snow_restore_id)
        self.snow_restore_id = self.root.after(150, self._restore_snow)

    def _animate_snow(self):
        if self.root.winfo_ismapped():
            self._position_snow()
            for item, speed in self.flakes:
                x, y, _, _ = self.field.coords(item)
                if y >= self.root.winfo_height():
                    self.field.move(item, random.randrange(self.root.winfo_width()) - x, -y-5)
                else:
                    self.field.move(item, random.uniform(-0.45, 0.45), speed)
        self.snow_timer = self.root.after(33, self._animate_snow)

    def _create_overlay(self) -> tk.Toplevel:
        """Create a click-through window for the footer or snow."""
        row = tk.Toplevel(self.root)
        row.withdraw()
        row.overrideredirect(True)
        row.transient(self.root)
        row.configure(bg="white" if self.snow else self.BG_MAIN)
        row.attributes("-topmost", bool(self.always_on_top_var.get()))
        row.attributes("-alpha", 0.0)
        row.update_idletasks()
        self._make_click_through(row)
        return row

    @staticmethod
    def _make_click_through(row):
        if sys.platform == "win32":
            user32 = ctypes.windll.user32
            hwnd = int(row.frame(), 0)
            get_style = user32.GetWindowLongPtrW
            get_style.argtypes = [ctypes.c_void_p, ctypes.c_int]
            get_style.restype = ctypes.c_ssize_t
            set_style = user32.SetWindowLongPtrW
            set_style.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
            set_style.restype = ctypes.c_ssize_t
            ex_style = get_style(hwnd, -20)
            set_style(hwnd, -20, ex_style | 0x00080000 | 0x00000020 | 0x08000000)

    def _position_overlay(
        self,
        row: tk.Toplevel,
        x: int,
        y: int,
        width: int,
        height: int,
    ) -> None:
        """Keep the overlay aligned even during a native Windows move loop."""
        user32 = ctypes.windll.user32
        set_window_pos = user32.SetWindowPos
        set_window_pos.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
        ]
        set_window_pos.restype = ctypes.c_int

        hwnd = int(row.frame(), 0)
        insert_after = ctypes.c_void_p(-1 if self.always_on_top_var.get() else 0)
        flags = 0x0010 | 0x0200
        if not set_window_pos(hwnd, insert_after, x, y, width, height, flags):
            raise ctypes.WinError()

    def _set_footer_shadow(self, visible: bool) -> None:
        """Fade the scrollable content into the app background above the button."""
        was_visible = self._footer_shadow_visible
        self._footer_shadow_visible = visible
        if sys.platform != "win32":
            return
        if self.root.state() == "withdrawn":
            return
        if self._shadow_restore_pending:
            return

        if not visible:
            if was_visible:
                for row in self._shadow_overlay_rows:
                    row.withdraw()
                self._shadow_geometry = None
            return
        if self.root.state() != "normal":
            for row in self._shadow_overlay_rows:
                row.withdraw()
            self._shadow_geometry = None
            return

        button_height = self.toggle_btn.winfo_height()
        if button_height <= 1:
            button_height = self.toggle_btn.winfo_reqheight()
        shadow_height = max(1, button_height // 2)

        while len(self._shadow_overlay_rows) < shadow_height:
            self._shadow_overlay_rows.append(self._create_overlay())
        while len(self._shadow_overlay_rows) > shadow_height:
            self._shadow_overlay_rows.pop().destroy()

        x = self.toggle_btn.winfo_rootx()
        y = self.toggle_btn.winfo_rooty() - shadow_height
        width = max(1, self.toggle_btn.winfo_width())
        geometry = (x, y, width, shadow_height)
        if shadow_height != self._shadow_height:
            for index, row in enumerate(self._shadow_overlay_rows):
                progress = index / max(1, shadow_height - 1)
                row.attributes("-alpha", progress ** 0.7)
            self._shadow_height = shadow_height

        geometry_changed = geometry != self._shadow_geometry
        for index, row in enumerate(self._shadow_overlay_rows):
            was_viewable = row.winfo_viewable()
            if not was_viewable:
                row.deiconify()
            if geometry_changed or not was_viewable or not was_visible:
                self._position_overlay(row, x, y + index, width, 1)
        if geometry_changed:
            self._shadow_geometry = geometry

    def _on_root_configure(self, event: tk.Event) -> None:
        if event.widget is self.root and self.snow and self.root.winfo_ismapped():
            self._position_snow()
            self._schedule_snow_restore()
        if event.widget is self.root and self._footer_shadow_visible:
            if self._shadow_restore_pending:
                if self.root.state() == "normal":
                    self._schedule_footer_shadow_restore()
                return
            self._shadow_geometry = None
            self._set_footer_shadow(True)

    def _on_root_map(self, event: tk.Event) -> None:
        if event.widget is self.root:
            self._schedule_footer_shadow_restore()

    def _on_root_unmap(self, event: tk.Event) -> None:
        if event.widget is self.root:
            self._shadow_restore_pending = True
            if self._shadow_restore_after_id is not None:
                self.root.after_cancel(self._shadow_restore_after_id)
                self._shadow_restore_after_id = None
            for row in self._shadow_overlay_rows:
                row.withdraw()
            self._shadow_geometry = None

    def _schedule_footer_shadow_restore(self) -> None:
        if self._shadow_restore_after_id is None:
            self._shadow_restore_after_id = self.root.after(
                self.SHADOW_RESTORE_DELAY_MS,
                self._restore_footer_shadow_after_map,
            )

    def _restore_footer_shadow_after_map(self) -> None:
        self._shadow_restore_after_id = None
        if self.root.state() != "normal":
            return
        self._shadow_restore_pending = False
        self._shadow_geometry = None
        self._apply_always_on_top(bool(self.always_on_top_var.get()))
        self._on_scrollbar_update(*self.content_canvas.yview())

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
        main_frame = tk.Frame(self.root, bg=self.BG_MAIN)
        main_frame.pack(fill=tk.BOTH, expand=True)

        scroll_frame = tk.Frame(main_frame, bg=self.BG_MAIN)
        scroll_frame.pack(fill=tk.BOTH, expand=True)

        self.content_canvas = tk.Canvas(
            scroll_frame,
            bg=self.BG_MAIN,
            highlightthickness=0,
            borderwidth=0,
        )
        self.scrollbar_canvas = tk.Canvas(
            scroll_frame,
            width=12,
            bg=self.BG_MAIN,
            highlightthickness=0,
            borderwidth=0,
            cursor="hand2",
        )
        self.content_canvas.configure(yscrollcommand=self._on_scrollbar_update)
        # Keep the scrollbar inside the existing 18 px right margin.
        self.scrollbar_canvas.place(relx=1, anchor="ne", relheight=1)
        self.content_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar_canvas.bind("<Configure>", self._draw_scrollbar)
        self.scrollbar_canvas.bind("<Button-1>", self._on_scrollbar_press)
        self.scrollbar_canvas.bind("<B1-Motion>", self._on_scrollbar_motion)
        self.scrollbar_canvas.bind("<ButtonRelease-1>", self._on_scrollbar_release)
        self.scrollbar_canvas.bind("<Enter>", self._on_scrollbar_enter)
        self.scrollbar_canvas.bind("<Leave>", self._on_scrollbar_leave)

        outer = tk.Frame(self.content_canvas, bg=self.BG_MAIN, padx=18, pady=12)
        self.content_window = self.content_canvas.create_window((0, 0), window=outer, anchor="nw")
        outer.bind("<Configure>", self._update_scroll_region)
        self.content_canvas.bind("<Configure>", self._resize_scroll_content)

        footer = tk.Frame(main_frame, bg=self.BG_MAIN, padx=18)
        footer.pack(side=tk.BOTTOM, fill=tk.X, pady=(0, 12))

        # Top corner links: left ("Jersey Drush") and right ("v1.0.4")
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
            text="v1.0.4",
            font=("Segoe UI", 8),
            fg=self.TEXT_SUBTLE,
            bg=self.BG_MAIN,
            anchor="ne",
        )
        version_lbl.pack(side=tk.RIGHT)
        self.snow_btn = tk.Button(
            top_links_row, text="❄", command=self._toggle_snow,
            font=("Segoe UI Symbol", 12), bg=self.BG_MAIN, fg="#BDE7FF",
            activebackground=self.ACCENT_BLUE, activeforeground="white",
            bd=0, relief="flat", cursor="hand2", padx=5, pady=0,
        )
        self._check_season()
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

        tk.Label(
            interval_card,
            text="Press Duration",
            bg=self.BG_CARD,
            fg=self.TEXT_SECONDARY,
            font=("Segoe UI", 9),
        ).grid(row=2, column=0, columnspan=4, sticky="w", pady=(10, 6))

        self.duration_sec_var = tk.StringVar(value="0")
        self.duration_ms_var = tk.StringVar(value="50")

        duration_sec_entry = ttk.Entry(
            interval_card,
            textvariable=self.duration_sec_var,
            width=8,
            style="Win11.TEntry",
            justify="center",
        )
        duration_sec_entry.grid(row=3, column=0, padx=(0, 6))
        tk.Label(
            interval_card,
            text="sec",
            bg=self.BG_CARD,
            fg=self.TEXT_PRIMARY,
            font=("Segoe UI", 10),
        ).grid(row=3, column=1, padx=(0, 16), sticky="w")

        duration_ms_entry = ttk.Entry(
            interval_card,
            textvariable=self.duration_ms_var,
            width=8,
            style="Win11.TEntry",
            justify="center",
        )
        duration_ms_entry.grid(row=3, column=2, padx=(0, 6))
        tk.Label(
            interval_card,
            text="ms",
            bg=self.BG_CARD,
            fg=self.TEXT_PRIMARY,
            font=("Segoe UI", 10),
        ).grid(row=3, column=3, sticky="w")

        # Input mode selection card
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
            text="Input Mode",
            bg=self.BG_CARD,
            fg=self.TEXT_SECONDARY,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(0, 4))

        self.input_mode_var = tk.StringVar(value="mouse")
        input_modes = [
            ("Mouse Only", "mouse"),
            ("Keyboard Only", "keyboard"),
            ("Mouse + Keyboard", "combined"),
        ]
        for label_text, mode_val in input_modes:
            rb = Win11RadioButton(
                mode_card,
                text=label_text,
                value=mode_val,
                variable=self.input_mode_var,
                icons=self.win11_icons,
                bg=self.BG_CARD,
                fg=self.TEXT_PRIMARY,
                command=self._save_settings,
            )
            rb.pack(anchor="w")

        tk.Label(
            mode_card,
            text="Mouse Buttons",
            bg=self.BG_CARD,
            fg=self.TEXT_SECONDARY,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(8, 4))
        tk.Label(
            mode_card,
            text="Used by Mouse Only and Mouse + Keyboard",
            bg=self.BG_CARD,
            fg=self.TEXT_SUBTLE,
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(0, 3))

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

        point_row = tk.Frame(mode_card, bg=self.BG_CARD)
        point_row.pack(fill=tk.X, pady=(7, 4))
        self.pick_btn = tk.Button(
            point_row, text="Pick point", command=self._pick_point,
            bg=self.ACCENT_BLUE, fg="white", relief="flat", bd=0, cursor="hand2",
        )
        self.pick_btn.pack(side=tk.LEFT)
        self.reset_btn = tk.Button(
            point_row, text="Reset", command=lambda: self._set_point(None),
            bg=self.BG_INPUT, fg="white", relief="flat", bd=0, cursor="hand2",
        )
        self.reset_btn.pack(side=tk.RIGHT)
        self.point_label = tk.Label(point_row, bg=self.BG_CARD, fg=self.TEXT_SECONDARY)
        self.point_label.pack(expand=True)
        self._show_point()

        click_key_row = tk.Frame(mode_card, bg=self.BG_CARD)
        click_key_row.pack(fill=tk.X, pady=(4, 0))
        tk.Label(
            click_key_row,
            text="Key:",
            bg=self.BG_CARD,
            fg=self.TEXT_SECONDARY,
            font=("Segoe UI", 9),
        ).pack(side=tk.LEFT, padx=(0, 6))
        self.click_key_label_var = tk.StringVar(value=format_key_tokens(self.click_key_tokens))
        tk.Label(
            click_key_row,
            textvariable=self.click_key_label_var,
            bg=self.BG_INPUT,
            fg=self.TEXT_PRIMARY,
            font=("Segoe UI Semibold", 9),
            padx=8,
            pady=2,
            wraplength=180,
            justify=tk.LEFT,
        ).pack(side=tk.LEFT)
        self.click_key_btn = tk.Button(
            click_key_row,
            text="Choose Keys",
            command=self.start_click_key_capture,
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
        self.click_key_btn.pack(side=tk.RIGHT)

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

        self.disable_suppression = bool(self.settings["disable_hotkey_suppression"])
        self.disable_suppression_var = tk.BooleanVar(value=self.disable_suppression)
        Win11CheckBox(
            window_card,
            text="Disable Hotkey Suppression",
            variable=self.disable_suppression_var,
            icons=self.win11_icons,
            bg=self.BG_CARD,
            fg=self.TEXT_PRIMARY,
            command=self._on_suppression_toggle,
        ).pack(anchor="w", pady=(4, 0))

        # Save settings whenever interval fields change
        self.sec_var.trace_add("write", lambda *_: self._save_settings())
        self.ms_var.trace_add("write", lambda *_: self._save_settings())
        self.duration_sec_var.trace_add("write", lambda *_: self._save_settings())
        self.duration_ms_var.trace_add("write", lambda *_: self._save_settings())

        # Large Win11-style blue action button
        self.toggle_btn = tk.Button(
            footer,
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

    def _show_point(self):
        label = "At cursor" if self.point is None else f"X {self.point[0]}   Y {self.point[1]}"
        self.point_label.configure(text=label)
        self.reset_btn.configure(state="normal" if self.point and not self.is_running else "disabled")
        self.pick_btn.configure(state="disabled" if self.is_running else "normal")

    def _set_point(self, point):
        self.point = point
        self._show_point()
        self._save_settings()

    def _pick_point(self):
        if self.is_running or self.picker or self.is_capturing_hotkey or self.is_capturing_click_key:
            return
        win = self.picker = tk.Toplevel(self.root)
        win.withdraw()
        win.overrideredirect(True)
        win.configure(bg="black", cursor="crosshair")
        win.attributes("-topmost", True)
        win.attributes("-alpha", 0.25)
        if sys.platform == "win32":
            metric = ctypes.windll.user32.GetSystemMetrics
            x, y, w, h = map(metric, (76, 77, 78, 79))
        else:
            x, y, w, h = 0, 0, win.winfo_screenwidth(), win.winfo_screenheight()
        win.geometry(f"{w}x{h}+{x}+{y}")
        tk.Label(win, text="Click to select   •   Esc to cancel", font=("Segoe UI", 16),
                 bg="black", fg="white").place(x=24-x, y=24-y)

        def finish(event=None):
            if event is not None:
                self._set_point(tuple(self.mouse_controller.position))
            win.destroy()
            self.picker = None

        win.bind("<ButtonRelease-1>", finish)
        win.bind("<ButtonRelease-3>", lambda e: finish())
        win.bind("<Escape>", lambda e: finish())
        win.protocol("WM_DELETE_WINDOW", finish)
        win.deiconify()
        win.focus_force()

    def _apply_always_on_top(self, enabled: bool) -> None:
        """Keep the window above all other windows when enabled."""
        try:
            self.root.attributes("-topmost", bool(enabled))
            if self.snow:
                self.snow.attributes("-topmost", bool(enabled))
                self._schedule_snow_restore()
            for row in self._shadow_overlay_rows:
                row.attributes("-topmost", bool(enabled))
            if self.root.state() == "normal" and self._footer_shadow_visible:
                self._shadow_geometry = None
                self._set_footer_shadow(True)
        except tk.TclError:
            pass

    def _on_suppression_toggle(self) -> None:
        self.disable_suppression = self.disable_suppression_var.get()
        self._save_settings()

    def _on_always_on_top_toggle(self) -> None:
        """Apply Always on Top state and save settings."""
        self._apply_always_on_top(bool(self.always_on_top_var.get()))
        self._save_settings()

    def _apply_loaded_settings_to_ui(self) -> None:
        """Populate UI controls with loaded settings values."""
        self.hotkey_str = str(self.settings.get("hotkey", DEFAULT_SETTINGS["hotkey"]))
        self.sec_var.set(str(self.settings.get("sec", "0")))
        self.ms_var.set(str(self.settings.get("ms", "100")))
        self.duration_sec_var.set(str(self.settings.get("duration_sec", "0")))
        self.duration_ms_var.set(str(self.settings.get("duration_ms", "50")))

        mode = str(self.settings.get("mode", "left"))
        if mode not in ("left", "right", "both"):
            mode = "left"
        self.mode_var.set(mode)

        input_mode = str(self.settings.get("input_mode", "mouse"))
        if input_mode not in ("mouse", "keyboard", "combined"):
            input_mode = "mouse"
        self.input_mode_var.set(input_mode)

        self.click_key_tokens = self._load_click_key_tokens()
        self._refresh_click_key_label()

        topmost = bool(self.settings.get("always_on_top", False))
        self.always_on_top_var.set(topmost)
        self._apply_always_on_top(topmost)

        self._refresh_hotkey_labels()
        self._save_settings()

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
        if self.is_capturing_click_key:
            with self._state_lock:
                self.is_capturing_click_key = False
                self._click_key_capture.clear()
            self.click_key_btn.configure(text="Choose Keys", bg=self.ACCENT_BLUE)
            self._refresh_click_key_label()
        with self._state_lock:
            self.is_capturing_hotkey = True
            self._capture_keys.clear()
            self._held_keys.clear()
            self._combo_triggered = False
            self._ui_refresh_pending = False
            self._click_key_capture.clear()
        self.bind_btn.configure(text="Waiting...", bg=self.ACCENT_BLUE_ACTIVE)
        self._refresh_hotkey_labels()

    def start_click_key_capture(self) -> None:
        """Capture a set of keys pressed together as the keyboard click targets."""
        if self.is_running:
            self.stop_clicking()
        if self.is_capturing_hotkey:
            with self._state_lock:
                self.is_capturing_hotkey = False
                self._capture_keys.clear()
            self.bind_btn.configure(text="Change Key", bg=self.ACCENT_BLUE)
            self._refresh_hotkey_labels()
        with self._state_lock:
            self.is_capturing_click_key = True
            self._click_key_capture.clear()
            self._held_keys.clear()
            self._combo_triggered = False
        self.click_key_btn.configure(text="Release keys to save", bg=self.ACCENT_BLUE_ACTIVE)
        self.click_key_label_var.set("Press key(s)...")

    def _finish_click_key_capture(self, captured_keys: list[str]) -> None:
        """Save the captured keyboard click targets."""
        valid_keys = list(dict.fromkeys(
            token for token in captured_keys if key_from_token(token) is not None
        ))
        if not valid_keys:
            return
        with self._state_lock:
            self.click_key_tokens = valid_keys
            self.is_capturing_click_key = False
            self._click_key_capture.clear()
        self.click_key_btn.configure(text="Choose Keys", bg=self.ACCENT_BLUE)
        self._refresh_click_key_label()
        self._save_settings()

    def _refresh_click_key_label(self) -> None:
        """Update the label for the selected keyboard click target."""
        self.click_key_label_var.set(format_key_tokens(self.click_key_tokens))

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
        return min(threading.TIMEOUT_MAX / 2, max(0.005, total))

    def _get_duration_seconds(self) -> float:
        """Parse the configured key or mouse-button hold duration."""
        try:
            sec = max(0.0, float(self.duration_sec_var.get().strip() or "0"))
        except ValueError:
            sec = 0.0
        try:
            ms = max(0.0, float(self.duration_ms_var.get().strip() or "0"))
        except ValueError:
            ms = 0.0
        return min(threading.TIMEOUT_MAX / 2, sec + (ms / 1000.0))

    def _drain_toggles(self):
        # Keep Tk calls out of the synchronous Windows keyboard hook.
        while True:
            try:
                self._toggle_requests.get_nowait()
            except queue.Empty:
                break
            self.toggle_clicking()
        self.root.after(10, self._drain_toggles)

    def _filter_hotkey(self, msg, data):
        if data.flags & 0x10:  # LLKHF_INJECTED, including our own key presses
            return False
        vk = data.vkCode
        if msg in (0x101, 0x105):  # WM_KEYUP, WM_SYSKEYUP
            self._physical_keys.pop(vk, None)
            if vk in self._suppressed_keys:
                self._suppressed_keys.remove(vk)
                self.kb_listener.suppress_event()
            return self.is_capturing_hotkey or self.is_capturing_click_key
        if vk in self._suppressed_keys:
            self.kb_listener.suppress_event()
        if vk in self._physical_keys:
            return False

        key = self._special_keys.get(vk) or keyboard.KeyCode.from_vk(vk)
        token = normalize_key_token(key)
        held = set(self._physical_keys.values())
        self._physical_keys[vk] = token
        if self.is_capturing_hotkey or self.is_capturing_click_key:
            return True
        required = parse_combo_tokens(self.hotkey_str)
        modifiers = {"Key.ctrl", "Key.shift", "Key.alt", "Key.alt_gr", "Key.cmd"}
        if (token in required and token not in held
                and required <= held | {token} and not (held & modifiers) - required):
            self._toggle_requests.put(None)
            if not self.disable_suppression:
                self._suppressed_keys.add(vk)
                self.kb_listener.suppress_event()
        # False skips pynput callbacks but still delivers the key to Windows.
        return False

    def _on_key_press(self, key: keyboard.Key | keyboard.KeyCode | None) -> None:
        """Track held keys, capture combinations, or toggle clicking when matched."""
        token = normalize_key_token(key)
        if token is None:
            return

        should_toggle = False
        should_refresh_capture = False
        should_refresh_click_key = False
        click_key_preview: list[str] = []

        with self._state_lock:
            was_held = token in self._held_keys
            self._held_keys.add(token)

            if token in self._generated_key_tokens:
                pass
            elif self.is_capturing_hotkey:
                if token not in self._capture_keys:
                    self._capture_keys.add(token)
                    should_refresh_capture = True
            elif self.is_capturing_click_key:
                if token not in self._click_key_capture:
                    self._click_key_capture.add(token)
                    click_key_preview = sorted(self._click_key_capture, key=sort_key_token)
                    should_refresh_click_key = True
            else:
                required = parse_combo_tokens(self.hotkey_str)
                if not was_held and required.issubset(self._held_keys) and not self._combo_triggered:
                    self._combo_triggered = True
                    should_toggle = True

        if should_refresh_capture:
            self._schedule_hotkey_label_refresh()
        elif should_refresh_click_key:
            try:
                self.root.after(
                    0,
                    lambda keys=click_key_preview: self.click_key_label_var.set(format_key_tokens(keys)),
                )
            except Exception:
                pass
        elif should_toggle:
            try:
                self.root.after(0, self.toggle_clicking)
            except Exception:
                pass

    def _on_key_release(self, key: keyboard.Key | keyboard.KeyCode | None) -> None:
        """Finalize captured key combination when keys are released."""
        token = normalize_key_token(key)

        combo_to_save: str | None = None
        click_keys_to_save: list[str] | None = None
        with self._state_lock:
            if token is not None:
                self._held_keys.discard(token)

            required = parse_combo_tokens(self.hotkey_str)
            if not required.issubset(self._held_keys):
                self._combo_triggered = False

            if self.is_capturing_hotkey and self._capture_keys and not self._held_keys:
                combo_to_save = serialize_combo(self._capture_keys)
            elif (
                self.is_capturing_click_key
                and token in self._click_key_capture
                and not self._held_keys
            ):
                click_keys_to_save = sorted(self._click_key_capture, key=sort_key_token)
                self.is_capturing_click_key = False

        if combo_to_save is not None:
            try:
                self.root.after(0, lambda s=combo_to_save: self._finish_hotkey_capture(s))
            except Exception:
                pass
        elif click_keys_to_save is not None:
            try:
                self.root.after(0, lambda keys=click_keys_to_save: self._finish_click_key_capture(keys))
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
        if self.picker or (self.click_thread and self.click_thread.is_alive()):
            return
        if self.is_running or self.is_capturing_hotkey or self.is_capturing_click_key:
            return

        self._save_settings()
        delay = self._get_interval_seconds()
        duration = self._get_duration_seconds()
        mode = self.mode_var.get()
        input_mode = self.input_mode_var.get()
        press_mouse = input_mode in ("mouse", "combined")
        press_keyboard = input_mode in ("keyboard", "combined")
        click_keys = [
            key
            for token in self.click_key_tokens
            if (key := key_from_token(token)) is not None
        ] if press_keyboard else []

        self.is_running = True
        self._show_point()
        self.stop_event.clear()
        self.status_lbl.configure(fg=self.STATUS_ON)
        self.toggle_btn.configure(bg=self.ACCENT_BLUE_ACTIVE)
        self._refresh_hotkey_labels()

        self.click_thread = threading.Thread(
            target=self._click_loop,
            args=(delay, mode, duration, click_keys, press_mouse, press_keyboard, initial_delay),
            daemon=True,
        )
        self.click_thread.start()
        self.root.after(100, self._check_worker, self.click_thread)

    def _check_worker(self, worker):
        if worker is self.click_thread and self.is_running:
            if worker.is_alive():
                self.root.after(100, self._check_worker, worker)
            else:
                self.stop_clicking()

    def stop_clicking(self) -> None:
        """Stop the background autoclicker loop."""
        self.is_running = False
        self.stop_event.set()
        if self.click_thread:
            self.click_thread.join(timeout=0.25)
        self._show_point()
        self.status_lbl.configure(fg=self.STATUS_OFF)
        self.toggle_btn.configure(bg=self.ACCENT_BLUE)
        self._refresh_hotkey_labels()

    def _click_loop(
        self,
        delay: float,
        mode: str,
        duration: float,
        click_keys: list[keyboard.Key | keyboard.KeyCode],
        press_mouse: bool,
        press_keyboard: bool,
        initial_delay: float = 0.0,
    ) -> None:
        """Press selected mouse buttons and keys, then repeat at the configured interval."""
        if initial_delay > 0.0 and self.stop_event.wait(initial_delay):
            return

        while not self.stop_event.is_set():
            held_buttons: list[mouse.Button] = []
            held_keys: list[tuple[str | None, keyboard.Key | keyboard.KeyCode]] = []
            generated_key_tokens: set[str] = set()
            try:
                if press_mouse:
                    if self.point is not None:
                        self.mouse_controller.position = self.point
                        if tuple(self.mouse_controller.position) != self.point:
                            self.stop_event.set()
                            return
                    if mode in ("left", "both"):
                        self.mouse_controller.press(mouse.Button.left)
                        held_buttons.append(mouse.Button.left)
                    if mode in ("right", "both"):
                        self.mouse_controller.press(mouse.Button.right)
                        held_buttons.append(mouse.Button.right)
                if press_keyboard:
                    for click_key in click_keys:
                        generated_key_token = normalize_key_token(click_key)
                        if generated_key_token is not None:
                            with self._state_lock:
                                self._generated_key_tokens.add(generated_key_token)
                            generated_key_tokens.add(generated_key_token)
                        key_pressed = False
                        try:
                            self.keyboard_controller.press(click_key)
                            key_pressed = True
                        finally:
                            if not key_pressed and generated_key_token is not None:
                                with self._state_lock:
                                    self._generated_key_tokens.discard(generated_key_token)
                                generated_key_tokens.discard(generated_key_token)
                        held_keys.append((generated_key_token, click_key))

                if duration > 0.0:
                    self.stop_event.wait(duration)
            finally:
                release_error: Exception | None = None
                for _, click_key in reversed(held_keys):
                    try:
                        self.keyboard_controller.release(click_key)
                    except Exception as exc:
                        if release_error is None:
                            release_error = exc
                with self._state_lock:
                    self._generated_key_tokens.difference_update(generated_key_tokens)
                for button in reversed(held_buttons):
                    try:
                        self.mouse_controller.release(button)
                    except Exception as exc:
                        if release_error is None:
                            release_error = exc
                if release_error is not None:
                    raise release_error

            if self.stop_event.is_set() or self.stop_event.wait(delay):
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
    if sys.platform == "win32":
        ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    JeraldAC(root)
    root.mainloop()


if __name__ == "__main__":
    main()
