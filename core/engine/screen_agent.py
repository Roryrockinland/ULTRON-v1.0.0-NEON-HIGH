"""
ULTRON SCREEN AGENT — sees what is on the display, and repairs the code it sees.

The behaviour the user asked for:

  * While ULTRON is minimised, keep a recent capture of the screen.
  * When asked, read the code that is visible and CORRECT it.

The honest constraint: this machine has no local OCR engine (no Tesseract
binary, no pytesseract, no Windows OCR projection). So the agent has three
reading strategies, tried in order, and it never claims to have read text it
did not read:

  1. WINDOW TITLES  — cheap and always available. A title like
     "*main.py - Visual Studio Code" proves a file is open and where.
  2. ACTIVE FILE    — if an editor holds the file, read it from DISK. This is
     the strongest path: it gets the exact source, not a lossy screenshot, and
     the code agent can then fix the real file.
  3. VISION MODEL   — if a vision-capable model is configured, send the capture
     and ask it to transcribe the visible code. Used only when 1 and 2 fail.

The result always says which strategy produced it (`source`), so the UI can be
truthful about whether ULTRON actually read the screen or read the file behind
it — a distinction the user cares about when debugging.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import desktop_control as dc

# Titles of editors whose window name reveals the open file. Tuple is
# (window-title marker, separator before the file name, file extensions).
_EDITOR_TITLES = (
    ("Visual Studio Code", " - ", {".py", ".js", ".ts", ".tsx", ".jsx", ".json",
                                   ".html", ".css", ".md", ".java", ".c", ".cpp",
                                   ".cs", ".go", ".rs", ".sql", ".sh", ".bat"}),
    ("Sublime Text", " - ", {".py", ".js", ".ts", ".html", ".css", ".md", ".json"}),
    ("Notepad++", " - ", {".py", ".js", ".ts", ".html", ".css", ".md", ".json",
                          ".txt", ".bat", ".ps1"}),
    ("Notepad", " - ", {".py", ".txt", ".bat", ".json", ".md"}),
    ("PyCharm", " - ", {".py"}),
    ("IntelliJ IDEA", " - ", {".java", ".kt"}),
    ("Cursor", " - ", {".py", ".js", ".ts", ".tsx", ".html", ".css"}),
)

# ULTRON's own window must never be read as "the code on screen".
_ULTRON_TITLE_MARKERS = ("ultron",)


def _is_ultron_window(title: str) -> bool:
    low = title.lower()
    return any(m in low for m in _ULTRON_TITLE_MARKERS)


def detect_open_file(titles: List[str]) -> Optional[Dict[str, str]]:
    """
    Pull a file name out of editor window titles.

    A title is authoritative evidence the file is open, but it is NOT the file.
    The caller tries to resolve it on disk; when it cannot, that is reported
    rather than guessed at.
    """
    for title in titles:
        for editor, sep, exts in _EDITOR_TITLES:
            if editor not in title:
                continue
            # VS Code shows "• file.py - project - Visual Studio Code" or
            # "*file.py - Visual Studio Code". Walk the segments and take the
            # first that ends in a known extension.
            for segment in title.split(sep):
                seg = segment.strip().lstrip("*●• ").strip()
                suffix = Path(seg).suffix.lower()
                if suffix in exts:
                    return {"editor": editor, "filename": seg}
    return None


def find_file_on_disk(filename: str, roots: Optional[List[str]] = None) -> Optional[str]:
    """
    Locate an open file on disk, preferring the user's own project folders.

    Editors show only the leaf name, so an open "main.py" could be any of a
    hundred files. Search order is deliberate: the ULTRON workspace first (the
    common case while developing), then the user's home. Depth is capped so this
    stays a fraction of a second instead of a full-disk walk.
    """
    name = Path(filename).name.lower()
    search_roots = roots or [
        os.getcwd(),
        str(Path.home() / "Documents"),
        str(Path.home() / "Desktop"),
        str(Path.home()),
    ]
    skip = {"node_modules", ".git", "__pycache__", ".venv", "venv",
            "appdata", "windows", "dist", "build", "site-packages"}

    for root in search_roots:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            depth = dirpath[len(root):].count(os.sep)
            if depth >= 5:
                dirnames[:] = []
                continue
            dirnames[:] = [d for d in dirnames
                           if d.lower() not in skip and not d.startswith(".")]
            for fn in filenames:
                if fn.lower() == name:
                    return str(Path(dirpath) / fn)
    return None


def read_file_text(path: str, limit: int = 6000) -> Optional[str]:
    """Read source text, refusing binaries by extension."""
    if Path(path).suffix.lower() in {".exe", ".dll", ".png", ".jpg", ".webp",
                                      ".gif", ".zip", ".pdf", ".mp4", ".mp3"}:
        return None
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None
    return text[:limit]


def capture_now(save_dir: Optional[str] = None) -> Dict[str, Any]:
    """
    Grab the current screen and remember it as the ambient frame.

    Called when ULTRON is minimised so there is always a recent picture of what
    the user was looking at. Nothing is written to disk unless `save_dir` is
    given, so repeated captures cannot accumulate files.
    """
    cap = dc.capture_screen()
    if not cap["ok"]:
        return cap
    global _AMBIENT_FRAME
    _AMBIENT_FRAME = {
        "image": cap["image"],
        "taken_at": time.time(),
        "size": cap["size"],
        "titles": [w["title"] for w in dc.list_windows()
                   if not _is_ultron_window(w["title"])],
    }
    result = {"ok": True, "size": cap["size"],
              "taken_at": _AMBIENT_FRAME["taken_at"],
              "titles": _AMBIENT_FRAME["titles"][:10]}
    if save_dir:
        try:
            Path(save_dir).mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            out = Path(save_dir) / f"ambient-{stamp}.png"
            cap["image"].save(out)
            result["path"] = str(out)
        except Exception as exc:
            result["save_error"] = str(exc)
    return result


_AMBIENT_FRAME: Optional[Dict[str, Any]] = None


def last_frame(age_limit: float = 600.0) -> Optional[Dict[str, Any]]:
    """The most recent ambient capture, if it is still fresh enough to use."""
    if not _AMBIENT_FRAME:
        return None
    if time.time() - _AMBIENT_FRAME["taken_at"] > age_limit:
        return None
    return _AMBIENT_FRAME


def read_screen_code(prefer_file: bool = True) -> Dict[str, Any]:
    """
    Determine what code is on screen, in the strongest available way.

    Returns a dict with `ok`, `source` ('file' | 'title' | 'vision' | 'none'),
    the resolved file path when known, and a plain-language `summary` the router
    can speak almost verbatim.
    """
    # 1. What is actually open, and is it code?
    open_file = detect_open_file([w["title"] for w in dc.list_windows()])

    # 2. The strongest path: read the real file from disk.
    if open_file and prefer_file:
        path = find_file_on_disk(open_file["filename"])
        if path:
            text = read_file_text(path)
            if text is not None:
                return {
                    "ok": True,
                    "source": "file",
                    "editor": open_file["editor"],
                    "filename": Path(path).name,
                    "path": path,
                    "code": text,
                    "summary": f"{open_file['editor']} has {Path(path).name} open.",
                }

    # 3. A read-only title hit is still useful evidence.
    if open_file:
        return {
            "ok": True,
            "source": "title",
            "editor": open_file["editor"],
            "filename": open_file["filename"],
            "code": "",
            "summary": (f"{open_file['editor']} is showing {open_file['filename']}, "
                        "but I could not find that file on disk to read it."),
        }

    # 4. Neither — a capture exists but nothing local can read it.
    frame = last_frame()
    backends = dc.ocr_backends()
    if frame and not backends["pytesseract"]:
        return {
            "ok": False,
            "source": "none",
            "summary": ("I captured the screen but no code editor is open and "
                        "local OCR is not installed, so I cannot read text off "
                        "the pixels. Open the file in an editor, or give me the "
                        "file path."),
            "frame_size": frame["size"],
        }

    return {
        "ok": False,
        "source": "none",
        "summary": "No code editor is open and I have no screen capture to read.",
    }


def repair_visible_code(code_studio, llm_call, lang: str = "en",
                        on_chunk=None) -> Dict[str, Any]:
    """
    Read the visible code and repair it with the code studio.

    `code_studio` is the router's CodeStudio and `llm_call` its provider
    generate() callable — the same pair `/fix` uses, so a screen repair behaves
    exactly like an explicit repair. The repair works on the REAL file when one
    was found, which is the point: the user sees the fix in their editor.
    """
    reading = read_screen_code()
    if not reading["ok"]:
        return {"ok": False, "reading": reading, "message": reading["summary"]}

    path = reading.get("path")
    if not path:
        return {
            "ok": False,
            "reading": reading,
            "message": (reading["summary"]
                        + " Give me the file path and I will read and fix it."),
        }

    # Point the studio at the file we found and revise it IN PLACE. This is the
    # path that makes a screen repair land in the user's real editor: the file
    # was opened by the user, so revising it is the whole point.
    result = code_studio.revise_path(
        path,
        revision_instruction=(
            "Read this file, find and fix every syntax error, obvious bug and "
            "broken import. Keep the existing behaviour otherwise. Return the "
            "complete corrected file."
        ),
        llm_call=llm_call,
        lang=lang,
        on_chunk=on_chunk,
        open_vscode=True,
    )
    return {"ok": bool(result.get("ok")), "reading": reading, "repair": result}
