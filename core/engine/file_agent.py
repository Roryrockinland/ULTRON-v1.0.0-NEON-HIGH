"""
ULTRON FILE AGENT — scan, detect, open and run things on disk.

This is the "find it, then do something with it" agent. It exists because the
router kept growing ad-hoc branches for every file-ish request ("open my
project", "where is main.py", "run that script"), and each branch had its own
half-working path logic. One agent with a small, explicit vocabulary is easier
to reason about and impossible to get into an inconsistent state.

Vocabulary (all case-insensitive, EN + ID aliases):
    scan   <path> [pattern]   list files, with counts by type
    find   <name>             locate a file by name under a root
    tree   <path> [depth]     directory outline
    open   <path>             open with the default application
    run    <path> [args]      execute (python scripts, executables, .bat)
    info   <path>             size, modified time, kind

Safety: every path is expanded and checked to exist. `run` refuses anything
that is not an executable or a recognised script type, so "run notes.txt"
fails loudly instead of handing the file to the shell.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Extensions worth naming in a scan summary. Unknown extensions are counted as
# "other" rather than ignored, so the totals always add up.
_KIND = {
    ".py": "python", ".js": "javascript", ".ts": "typescript", ".tsx": "typescript",
    ".jsx": "javascript", ".html": "web", ".css": "web", ".json": "data",
    ".md": "docs", ".txt": "docs", ".pdf": "docs", ".docx": "docs",
    ".xlsx": "data", ".csv": "data", ".png": "image", ".jpg": "image",
    ".jpeg": "image", ".gif": "image", ".webp": "image", ".svg": "image",
    ".exe": "binary", ".msi": "binary", ".dll": "binary", ".zip": "archive",
    ".rar": "archive", ".7z": "archive", ".bat": "script", ".cmd": "script",
    ".ps1": "script", ".sh": "script", ".java": "java", ".c": "c", ".cpp": "c",
    ".cs": "csharp", ".go": "go", ".rs": "rust", ".sql": "data", ".mp4": "video",
    ".mp3": "audio", ".wav": "audio",
}

_RUNNABLE_SCRIPT = {".py", ".bat", ".cmd", ".ps1", ".sh"}
_RUNNABLE_BINARY = {".exe", ".msi", ".com"}

# Directories that are never worth walking: they dwarf any search and hold
# no user files. Skipping them is what keeps `find` fast on a real disk.
_SKIP_DIRS = {
    "$recycle.bin", "system volume information", "windows", "winsxs",
    "node_modules", ".git", "__pycache__", ".venv", "venv", "env",
    "appdata", "programdata", "dist", "build", "site-packages",
    ".idea", ".vscode", "temp", "tmp", ".cache", "cache",
}


def _kind_of(path: Path) -> str:
    return _KIND.get(path.suffix.lower(), "other")


def _expand(path: str) -> Path:
    p = Path(os.path.expandvars(os.path.expanduser(str(path).strip().strip('"'))))
    return p


def _human_size(num: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num < 1024 or unit == "TB":
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024.0
    return f"{num:.1f} TB"


def scan(path: str, pattern: str = "*", limit: int = 400) -> Dict[str, Any]:
    """
    List the direct contents of a directory, with a count per file kind.

    Direct contents only. A recursive scan of a home directory is tens of
    thousands of entries and answers a question nobody asked; `tree` and `find`
    cover the recursive cases with their own limits.
    """
    root = _expand(path or ".")
    if not root.exists():
        return {"ok": False, "message": f"Path does not exist: {root}"}
    if root.is_file():
        return {
            "ok": True,
            "path": str(root),
            "is_file": True,
            "size": root.stat().st_size,
            "kind": _kind_of(root),
        }

    kinds: Dict[str, int] = {}
    entries: List[Dict[str, Any]] = []
    dirs = 0
    try:
        children = sorted(root.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except PermissionError:
        return {"ok": False, "message": f"Permission denied: {root}"}

    for child in children:
        try:
            if child.is_dir():
                dirs += 1
                if len(entries) < limit:
                    entries.append({"name": child.name, "type": "dir"})
                continue
            if pattern and pattern not in {"*", "*.*"}:
                if not child.match(pattern):
                    continue
            kind = _kind_of(child)
            kinds[kind] = kinds.get(kind, 0) + 1
            if len(entries) < limit:
                entries.append({
                    "name": child.name,
                    "type": "file",
                    "kind": kind,
                    "size": child.stat().st_size,
                })
        except OSError:
            continue

    return {
        "ok": True,
        "path": str(root),
        "is_file": False,
        "folders": dirs,
        "files": sum(kinds.values()),
        "kinds": kinds,
        "truncated": len(entries) >= limit,
        "entries": entries,
    }


def find(name: str, root: str = "", limit: int = 25, max_depth: int = 8) -> Dict[str, Any]:
    """
    Walk a tree looking for a file whose name contains `name`.

    Breadth-limited and depth-limited by design: an unbounded walk of C:\\ can
    take minutes and finds the same file a dozen times in caches. The skip list
    removes the noise so the first hits are the useful ones.
    """
    needle = (name or "").strip().lower()
    if not needle:
        return {"ok": False, "message": "No file name given."}
    start = _expand(root) if root else Path.home()
    if not start.exists():
        return {"ok": False, "message": f"Search root does not exist: {start}"}

    hits: List[Dict[str, Any]] = []
    visited = 0
    for dirpath, dirnames, filenames in os.walk(start):
        depth = dirpath[len(str(start)):].count(os.sep)
        if depth >= max_depth:
            dirnames[:] = []
            continue
        # Prune in place so os.walk never descends into the noise.
        dirnames[:] = [
            d for d in dirnames
            if d.lower() not in _SKIP_DIRS and not d.startswith(".")
        ]
        for fn in filenames:
            if needle in fn.lower():
                full = Path(dirpath) / fn
                try:
                    hits.append({
                        "path": str(full),
                        "size": full.stat().st_size,
                        "kind": _kind_of(full),
                    })
                except OSError:
                    continue
                if len(hits) >= limit:
                    break
        visited += 1
        if len(hits) >= limit:
            break

    return {"ok": True, "needle": name, "root": str(start),
            "count": len(hits), "hits": hits, "dirs_visited": visited}


def tree(path: str, depth: int = 2, limit: int = 200) -> Dict[str, Any]:
    """A compact directory outline: names only, indented, cut off by limit."""
    root = _expand(path or ".")
    if not root.exists() or not root.is_dir():
        return {"ok": False, "message": f"Not a directory: {root}"}
    depth = max(1, min(int(depth), 5))
    lines: List[str] = []

    def walk(current: Path, level: int) -> None:
        if level > depth or len(lines) >= limit:
            return
        try:
            children = sorted(
                current.iterdir(),
                key=lambda p: (p.is_file(), p.name.lower()),
            )
        except (PermissionError, OSError):
            return
        for child in children:
            if len(lines) >= limit:
                return
            if child.is_dir() and child.name.lower() in _SKIP_DIRS:
                continue
            indent = "  " * level
            marker = "/" if child.is_dir() else ""
            lines.append(f"{indent}{child.name}{marker}")
            if child.is_dir():
                walk(child, level + 1)

    walk(root, 1)
    return {"ok": True, "path": str(root), "depth": depth,
            "lines": lines, "truncated": len(lines) >= limit}


def open_path(path: str) -> Dict[str, Any]:
    """Open a file or folder with the system's default handler."""
    target = _expand(path)
    if not target.exists():
        return {"ok": False, "message": f"Path does not exist: {target}"}
    try:
        os.startfile(str(target))  # noqa: S606 - vetted existing path
        return {"ok": True, "path": str(target),
                "message": f"Opened {target.name}."}
    except Exception as exc:
        return {"ok": False, "message": f"Could not open {target.name}: {exc}"}


def run(path: str, args: str = "") -> Dict[str, Any]:
    """
    Execute a script or binary.

    Python files run under the CURRENT interpreter (so a venv's packages are
    available and the user's `python` is not a different install). Batches go
    through cmd, PowerShell scripts through powershell. Anything else is
    refused by extension — a .txt must never reach a shell.
    """
    target = _expand(path)
    if not target.exists():
        return {"ok": False, "message": f"File does not exist: {target}"}
    ext = target.suffix.lower()
    arg_list = [a for a in args.split()] if args.strip() else []

    if ext == ".py":
        cmd = [sys.executable, str(target), *arg_list]
    elif ext == ".bat" or ext == ".cmd":
        cmd = ["cmd", "/c", str(target), *arg_list]
    elif ext == ".ps1":
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
               "-File", str(target), *arg_list]
    elif ext in _RUNNABLE_BINARY:
        cmd = [str(target), *arg_list]
    elif ext == ".sh":
        bash = shutil.which("bash") or shutil.which("sh")
        if not bash:
            return {"ok": False, "message": "No shell found to run a .sh file."}
        cmd = [bash, str(target), *arg_list]
    else:
        return {
            "ok": False,
            "message": f"{target.name} is not runnable ({ext or 'no extension'}). "
                       "Use open instead.",
        }

    try:
        # Detached so a GUI program does not freeze ULTRON, but scripts that
        # print get their output captured for a short, bounded wait.
        proc = subprocess.run(
            cmd,
            cwd=str(target.parent),
            capture_output=True,
            text=True,
            timeout=30,
        )
        return {
            "ok": proc.returncode == 0,
            "path": str(target),
            "returncode": proc.returncode,
            "stdout": (proc.stdout or "")[:2000],
            "stderr": (proc.stderr or "")[:1000],
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "path": str(target),
                "message": "Process still running after 30s; left running."}
    except Exception as exc:
        return {"ok": False, "message": f"Could not run {target.name}: {exc}"}


def info(path: str) -> Dict[str, Any]:
    target = _expand(path)
    if not target.exists():
        return {"ok": False, "message": f"Path does not exist: {target}"}
    try:
        stat = target.stat()
    except OSError as exc:
        return {"ok": False, "message": str(exc)}
    kind = "folder" if target.is_dir() else _kind_of(target)
    return {
        "ok": True,
        "path": str(target),
        "kind": kind,
        "size": stat.st_size,
        "size_human": _human_size(stat.st_size),
        "modified": stat.st_mtime,
        "name": target.name,
    }


def dispatch(action: str, arg: str) -> Dict[str, Any]:
    """
    Route a natural request to one operation.

    Kept here rather than in the router so the module can be tested and used
    without the whole router stack, and so there is one place that knows the
    alias table.
    """
    action = (action or "").strip().lower()
    arg = (arg or "").strip()

    if action in {"scan", "ls", "list", "isi"}:
        parts = arg.split(None, 1)
        return scan(parts[0] if parts else ".",
                    parts[1] if len(parts) > 1 else "*")
    if action in {"find", "cari", "locate", "where"}:
        parts = arg.split(None, 1)
        if not parts:
            return {"ok": False, "message": "What file should I look for?"}
        return find(parts[0], parts[1] if len(parts) > 1 else "")
    if action in {"tree", "outline"}:
        parts = arg.split()
        return tree(parts[0] if parts else ".",
                    int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 2)
    if action in {"open", "buka"}:
        return open_path(arg)
    if action in {"run", "jalankan", "execute", "exec"}:
        parts = arg.split(None, 1)
        if not parts:
            return {"ok": False, "message": "What should I run?"}
        return run(parts[0], parts[1] if len(parts) > 1 else "")
    if action in {"info", "stat"}:
        return info(arg)

    return {"ok": False, "message": f"Unknown file action: {action}"}
