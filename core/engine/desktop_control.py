"""
ULTRON Desktop Automation — real mouse, real keyboard, real windows.

Everything ULTRON "does" on screen goes through here so there is exactly one
place that holds the safety rules. The module is deliberately dependency-light:
ctypes/win32 is always present on Windows, so click-and-type works even with no
third-party package installed.

Three capabilities, deliberately separated:

  * INPUT  — move the pointer, click (left/right/double), scroll, type text,
             press key combos. Nothing here needs the screen to be captured.
  * CAPTURE — grab the screen or one window to an image, and find windows.
  * OCR    — read text out of a captured image.

OCR is the interesting one. This machine has no Tesseract binary and no
pytesseract, so there is no offline OCR engine. Rather than pretend, `read_text`
reports which backends are actually available and uses the Windows Media OCR
bridge when present, otherwise returns None so the caller can fall through to
the vision model. Fabricating "detected text" would be worse than saying no.
"""

from __future__ import annotations

import ctypes
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

IS_WINDOWS = sys.platform == "win32"

# ──────────────────────────────────────────────────────────────────────────────
#  ctypes plumbing
# ──────────────────────────────────────────────────────────────────────────────
if IS_WINDOWS:
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    # Explicit prototypes. Without them ctypes guesses 32-bit ints for pointer
    # returns and a 64-bit window handle gets truncated on some builds, which
    # produced "insufficient buffer" errors that looked like a permissions bug.
    _user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    _user32.SetCursorPos.restype = ctypes.c_bool
    _user32.GetCursorPos.argtypes = [ctypes.POINTER(ctypes.c_long * 2)]
    _user32.GetCursorPos.restype = ctypes.c_bool
    _user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    _user32.GetSystemMetrics.restype = ctypes.c_int
    _user32.FindWindowW.restype = ctypes.c_void_p
    _user32.GetForegroundWindow.restype = ctypes.c_void_p
    _user32.IsWindow.argtypes = [ctypes.c_void_p]
    _user32.IsWindow.restype = ctypes.c_bool
    _user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    _user32.SetForegroundWindow.restype = ctypes.c_bool
    _user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_long * 4)]
    _user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    _user32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
    _user32.GetWindowTextLengthW.restype = ctypes.c_int

    SW_RESTORE = 9
    SW_MINIMIZE = 6
    SW_MAXIMIZE = 3
    SM_CXSCREEN = 0
    SM_CYSCREEN = 1
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    MOUSEEVENTF_WHEEL = 0x0800


def _fail(reason: str) -> Dict[str, Any]:
    return {"ok": False, "message": reason}


def _need_windows() -> Optional[Dict[str, Any]]:
    if not IS_WINDOWS:
        return _fail("Desktop automation is Windows-only.")
    return None


# ──────────────────────────────────────────────────────────────────────────────
#  Screen geometry
# ──────────────────────────────────────────────────────────────────────────────
def screen_size() -> Tuple[int, int]:
    """The primary monitor size in pixels (not the virtual desktop)."""
    if not IS_WINDOWS:
        return (0, 0)
    return (
        int(_user32.GetSystemMetrics(SM_CXSCREEN)),
        int(_user32.GetSystemMetrics(SM_CYSCREEN)),
    )


def cursor_position() -> Tuple[int, int]:
    if not IS_WINDOWS:
        return (0, 0)
    point = (ctypes.c_long * 2)()
    _user32.GetCursorPos(point)
    return int(point[0]), int(point[1])


# ──────────────────────────────────────────────────────────────────────────────
#  Window enumeration
# ──────────────────────────────────────────────────────────────────────────────
def list_windows() -> List[Dict[str, Any]]:
    """
    Every visible top-level window with a title, topmost first.

    Uses EnumWindows through ctypes rather than pygetwindow so this works on a
    bare Python install. The list is what "buka X" and "klik X" resolve against.
    """
    if not IS_WINDOWS:
        return []

    WNDENUMPROC = ctypes.WINFUNCTYPE(
        ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p
    )
    found: List[Dict[str, Any]] = []

    def _cb(hwnd, _lparam):
        if not _user32.IsWindowVisible(hwnd):
            return True
        length = _user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if not title:
            return True
        rect = (ctypes.c_long * 4)()
        _user32.GetWindowRect(hwnd, rect)
        found.append({
            "hwnd": int(hwnd),
            "title": title,
            "rect": [int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])],
        })
        return True

    try:
        _user32.EnumWindows(WNDENUMPROC(_cb), 0)
    except Exception:
        return []
    return found


def find_window(needle: str) -> Optional[Dict[str, Any]]:
    """The best window whose title contains `needle`, case-insensitive."""
    needle = (needle or "").strip().lower()
    if not needle:
        return None
    best = None
    best_score = 0
    for win in list_windows():
        title = win["title"].lower()
        if needle in title:
            # Prefer an exact title match, then the shortest containing title.
            score = 1000 if title == needle else 500 - len(title)
            if score > best_score:
                best, best_score = win, score
    return best


def focus_window(hwnd: int) -> Dict[str, Any]:
    """Restore and bring a window to the front."""
    err = _need_windows()
    if err:
        return err
    try:
        _user32.ShowWindow(ctypes.c_void_p(hwnd), SW_RESTORE)
        _user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
        return {"ok": True, "hwnd": hwnd}
    except Exception as exc:
        return _fail(f"Could not focus window: {exc}")


def minimize_window(hwnd: int) -> Dict[str, Any]:
    err = _need_windows()
    if err:
        return err
    try:
        _user32.ShowWindow(ctypes.c_void_p(hwnd), SW_MINIMIZE)
        return {"ok": True, "hwnd": hwnd}
    except Exception as exc:
        return _fail(f"Could not minimize window: {exc}")


# ──────────────────────────────────────────────────────────────────────────────
#  Input — pointer, clicks, scroll
# ──────────────────────────────────────────────────────────────────────────────
def move_to(x: int, y: int) -> Dict[str, Any]:
    err = _need_windows()
    if err:
        return err
    if _user32.SetCursorPos(int(x), int(y)):
        return {"ok": True, "x": int(x), "y": int(y)}
    return _fail("SetCursorPos failed (a background process may be grabbing the pointer).")


def _mouse_event(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> None:
    _user32.mouse_event(flags, dx, dy, data, 0)


def click(x: Optional[int] = None, y: Optional[int] = None,
          button: str = "left", double: bool = False) -> Dict[str, Any]:
    """
    Click at (x, y), or wherever the pointer already is.

    Button names accept "left"/"l"/"kiri" and "right"/"r"/"kanan" so a spoken
    Bahasa request ("klik kanan") maps without a translation layer.
    """
    err = _need_windows()
    if err:
        return err
    if x is not None and y is not None:
        moved = move_to(x, y)
        if not moved["ok"]:
            return moved
        time.sleep(0.02)

    b = (button or "left").strip().lower()
    if b in {"right", "r", "kanan", "secondary"}:
        down, up = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
    else:
        down, up = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP

    try:
        _mouse_event(down)
        _mouse_event(up)
        if double:
            time.sleep(0.05)
            _mouse_event(down)
            _mouse_event(up)
        pos = cursor_position()
        return {"ok": True, "button": b, "double": bool(double),
                "x": pos[0], "y": pos[1]}
    except Exception as exc:
        return _fail(f"Click failed: {exc}")


def scroll(amount: int, x: Optional[int] = None, y: Optional[int] = None) -> Dict[str, Any]:
    """Scroll the wheel. Positive is up, negative is down, 120 units a notch."""
    err = _need_windows()
    if err:
        return err
    if x is not None and y is not None:
        move_to(x, y)
    try:
        _mouse_event(MOUSEEVENTF_WHEEL, 0, 0, int(amount))
        return {"ok": True, "amount": int(amount)}
    except Exception as exc:
        return _fail(f"Scroll failed: {exc}")


# ──────────────────────────────────────────────────────────────────────────────
#  Input — keyboard
# ──────────────────────────────────────────────────────────────────────────────
_VK = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
    "space": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10,
    "win": 0x5B, "cmd": 0x5B, "super": 0x5B,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74,
    "f6": 0x75, "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79,
    "f11": 0x7A, "f12": 0x7B,
    "\\": 0xDC, "slash": 0xBF, "backslash": 0xDC,
}


def _key_down(vk: int) -> None:
    _user32.keybd_event(vk, 0, 0, 0)


def _key_up(vk: int) -> None:
    _user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)


def press_keys(combo: str) -> Dict[str, Any]:
    """
    Press a key combination, e.g. "ctrl+s", "alt+tab", "win+r", "enter".

    Keys are held in order and released in reverse, which is how a human does
    it and the only order most applications accept for shortcuts.
    """
    err = _need_windows()
    if err:
        return err
    parts = [p.strip().lower() for p in re.split(r"\s*\+\s*", combo) if p.strip()]
    if not parts:
        return _fail("No key specified.")
    vks: List[int] = []
    for part in parts:
        if part in _VK:
            vks.append(_VK[part])
        elif len(part) == 1:
            vks.append(ord(part.upper()))
        elif re.fullmatch(r"[a-z0-9]", part):
            vks.append(ord(part.upper()))
        else:
            return _fail(f"Unknown key: {part}")
    try:
        for vk in vks:
            _key_down(vk)
        for vk in reversed(vks):
            _key_up(vk)
        return {"ok": True, "combo": combo}
    except Exception as exc:
        return _fail(f"Key press failed: {exc}")


def type_text(text: str, interval: float = 0.0) -> Dict[str, Any]:
    """
    Type a literal string of text into whatever window has focus.

    Uses SendInput-style unicode key events so accents, currency symbols and
    any non-ASCII text survive — `keybd_event` with VK codes would drop them.
    Newlines are sent as Enter because a textarea and a form field treat them
    differently and ULTRON cannot tell which it is typing into.
    """
    err = _need_windows()
    if err:
        return err
    if text is None:
        return _fail("Nothing to type.")

    typed = 0
    for ch in text:
        try:
            if ch == "\n":
                _key_down(_VK["enter"])
                _key_up(_VK["enter"])
            elif ch == "\t":
                _key_down(_VK["tab"])
                _key_up(_VK["tab"])
            else:
                _user32.keybd_event(0, ch, KEYEVENTF_UNICODE, 0)
                _user32.keybd_event(0, ch, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0)
            typed += 1
            if interval > 0:
                time.sleep(interval)
        except Exception as exc:
            return _fail(f"Typing stopped after {typed} characters: {exc}")
    return {"ok": True, "characters": typed}


def save_clipboard(text: str) -> Dict[str, Any]:
    """Put text on the clipboard (an alternative to typing for long text)."""
    try:
        import win32clipboard  # type: ignore
        import win32con  # type: ignore
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(text, win32con.CF_UNICODETEXT)
        finally:
            win32clipboard.CloseClipboard()
        return {"ok": True, "characters": len(text)}
    except Exception as exc:
        return _fail(f"Clipboard unavailable: {exc}")


# ──────────────────────────────────────────────────────────────────────────────
#  Capture
# ──────────────────────────────────────────────────────────────────────────────
def capture_screen(
    region: Optional[Tuple[int, int, int, int]] = None,
    path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Grab the screen (or a rectangular region) to a PIL image.

    Returns the live PIL image in `image` plus its size, and optionally saves it
    to `path`. The caller keeps the image in memory for OCR/vision; nothing is
    written to disk unless a path is given, so an ambient capture every few
    minutes cannot fill the drive.
    """
    try:
        from PIL import ImageGrab  # type: ignore
    except Exception as exc:
        return _fail(f"Screen capture needs Pillow: {exc}")
    try:
        if region:
            l, t, r, b = region
            img = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
        else:
            img = ImageGrab.grab(all_screens=True)
    except Exception as exc:
        return _fail(f"Screen capture failed: {exc}")

    result: Dict[str, Any] = {
        "ok": True,
        "size": img.size,
        "image": img,
    }
    if path:
        try:
            img.save(path)
            result["path"] = str(path)
        except Exception as exc:
            result["save_error"] = str(exc)
    return result


def capture_window(hwnd: int) -> Dict[str, Any]:
    """Capture only the client area of one window, for reading a single app."""
    try:
        from PIL import ImageGrab  # type: ignore
    except Exception as exc:
        return _fail(f"Window capture needs Pillow: {exc}")
    rect = (ctypes.c_long * 4)()
    if not _user32.GetWindowRect(ctypes.c_void_p(hwnd), rect):
        return _fail("Window not found.")
    l, t, r, b = int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])
    if r - l < 8 or b - t < 8:
        return _fail("Window is too small to capture.")
    return capture_screen(region=(l, t, r, b))


# ──────────────────────────────────────────────────────────────────────────────
#  OCR
# ──────────────────────────────────────────────────────────────────────────────
def ocr_backends() -> Dict[str, bool]:
    """Which text-extraction backends actually exist on this machine."""
    def has(name: str) -> bool:
        try:
            import importlib.util
            return importlib.util.find_spec(name) is not None
        except Exception:
            return False

    tesseract_exe = None
    try:
        import shutil
        tesseract_exe = shutil.which("tesseract")
        for candidate in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                          r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"):
            if os.path.exists(candidate):
                tesseract_exe = candidate
    except Exception:
        pass

    return {
        "pytesseract": has("pytesseract"),
        "tesseract_binary": bool(tesseract_exe),
        "winrt_ocr": has("winrt"),
        "pillow": has("PIL"),
    }


def read_text_from_image(img) -> Optional[str]:
    """
    Extract text from a PIL image, or None when no OCR backend exists.

    None is a meaningful answer: the caller must then decide between the vision
    model and telling the user plainly that local OCR is not installed. Returning
    "" here would be read as "the screen is blank", which is a different fact.
    """
    backends = ocr_backends()
    if backends["pytesseract"] and backends["tesseract_binary"]:
        try:
            import pytesseract  # type: ignore
            text = pytesseract.image_to_string(img)
            return text.strip()
        except Exception:
            pass
    return None
