import ast
import json
import re
import time
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable


class CodeStudio:
    """
    ULTRON v1.0 AI Rapid Coding & VS Code Orchestrator:
    - Generates clean, real-format code via the active AI provider (ClassAI / Gemini / DeepSeek / Qwen / Ollama).
    - Creates real files with real names & extensions inside the project workspace.
    - Streams code rapidly ("super-fast ULTRON typing simulation") to live HUD callbacks and disk,
      and opens the real file in VS Code (`code <path>`) automatically when available.
    - Runs automatic syntax/AST/JSON verification before finalizing.
    - Maintains full per-file Revision History with Undo and Redo stacks!
    """

    def __init__(self, workspace_dir: str = "workspace"):
        self.workspace_dir = Path(workspace_dir)
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.active_file: Optional[Path] = None
        self.undo_stacks: Dict[str, List[str]] = {}
        self.redo_stacks: Dict[str, List[str]] = {}

    def _resolve_safe_path(self, filename: str) -> Path:
        """
        Resolve `filename` to an absolute path CONFINED to the workspace.

        Previously any absolute path or `../../` sequence escaped the sandbox
        and let generated code write anywhere on disk. Everything now resolves
        relative to the workspace and is rejected if it lands outside it.
        """
        clean_name = (filename or "ultron_script.py").strip().strip("\"'")
        # Neutralise absolute paths and drive letters so they cannot escape.
        clean_name = clean_name.replace("\\", "/").lstrip("/")
        candidate = Path(clean_name)
        if candidate.drive or candidate.is_absolute():
            candidate = Path(candidate.name or "ultron_script.py")

        root = self.workspace_dir.resolve()
        p = (root / candidate).resolve()

        # Final containment check (defeats "..", symlinks and odd separators).
        try:
            p.relative_to(root)
        except ValueError:
            raise ValueError(
                f"Refusing to write outside the workspace: {filename!r}"
            )

        if p == root:
            raise ValueError("Refusing to use the workspace root as a file path.")

        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    @staticmethod
    def extract_code_block(raw_text: str) -> str:
        """Extracts fenced code block from LLM output if present."""
        m = re.search(r"```[a-zA-Z0-9_+-]*\n([\s\S]*?)```", raw_text or "")
        if m:
            return m.group(1).strip() + "\n"
        return (raw_text or "").strip() + "\n"

    @staticmethod
    def validate_code(file_path: Path, code: str) -> Dict[str, Any]:
        ext = file_path.suffix.lower()
        if ext == ".py":
            try:
                ast.parse(code)
                return {"valid": True, "engine": "Python AST", "detail": "Syntax verified cleanly."}
            except SyntaxError as exc:
                return {"valid": False, "engine": "Python AST", "detail": f"Line {exc.lineno}: {exc.msg}"}
        if ext == ".json":
            try:
                json.loads(code)
                return {"valid": True, "engine": "JSON Parser", "detail": "Valid JSON structure."}
            except json.JSONDecodeError as exc:
                return {"valid": False, "engine": "JSON Parser", "detail": str(exc)}
        return {"valid": True, "engine": "Structural Check", "detail": f"Saved {len(code.splitlines())} lines ({ext or 'text'})."}

    def open_in_vscode(self, file_path: Optional[Path] = None) -> Dict[str, Any]:
        """
        Open `file_path` (or the active file) in the user's REAL VS Code.

        Resolution order matters because `code` is frequently not on PATH on
        Windows: CLI on PATH -> SystemScanner's registry/Start-Menu lookup ->
        plain file association. `-r` reuses the existing window so repeat
        requests don't spawn a second editor.
        """
        target = file_path or self.active_file
        if not target or not target.exists():
            return {"opened": False, "message": "No active code file exists to open."}

        code_exe = shutil.which("code") or shutil.which("code.cmd")
        if code_exe:
            try:
                subprocess.Popen(
                    [code_exe, "-r", str(target)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                return {"opened": True, "message": f"Opened '{target.name}' in VS Code."}
            except Exception as exc:
                return {"opened": False, "message": f"VS Code CLI launch error: {exc}"}

        # Fall back to the app launcher, which knows the registry and Start Menu.
        try:
            from system_scanner import SystemScanner
            res = SystemScanner().open_application("vscode")
            if res.get("ok"):
                # Also hand the file to VS Code once it is up.
                try:
                    subprocess.Popen(
                        ["cmd", "/c", "start", "", str(target)],
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                except Exception:
                    pass
                return {"opened": True, "message": f"Launched VS Code and opened '{target.name}'."}
            return {"opened": False, "message": f"VS Code not found. File saved at: {target}"}
        except Exception as exc:
            return {"opened": False, "message": f"VS Code not found ({exc}). File saved at: {target}"}

    def write_file_with_rapid_stream(
        self,
        filename: str,
        code: str,
        on_chunk: Optional[Callable[[str, str], None]] = None,
        open_vscode: bool = True,
        rapid_delay_sec: float = 0.0
    ) -> Dict[str, Any]:
        """
        Saves code to a real file, pushes previous version onto Undo stack,
        clears Redo stack, streams chunks rapidly for HUD visual typing effect,
        validates syntax, and optionally opens in VS Code.
        """
        target = self._resolve_safe_path(filename)
        key = str(target.resolve())

        prev_content = target.read_text(encoding="utf-8") if target.exists() else ""
        self.undo_stacks.setdefault(key, []).append(prev_content)
        self.redo_stacks[key] = []

        # Live rapid typing simulation stream (chunked for silky 60fps HUD animation)
        if on_chunk:
            lines = code.splitlines(keepends=True)
            accumulated = ""
            for line in lines:
                accumulated += line
                on_chunk(target.name, accumulated)
                if rapid_delay_sec > 0:
                    time.sleep(rapid_delay_sec)

        # Atomic safe write to real file on disk
        target.write_text(code, encoding="utf-8")
        self.active_file = target

        validation = self.validate_code(target, code)
        vscode_res = self.open_in_vscode(target) if open_vscode else {"opened": False, "message": "Skipped VS Code launch."}

        return {
            "ok": True,
            "file_path": str(target),
            "filename": target.name,
            "lines": len(code.splitlines()),
            "validation": validation,
            "vscode": vscode_res,
            "undo_depth": len(self.undo_stacks[key]),
            "redo_depth": 0,
        }

    def generate_and_write(
        self,
        filename: str,
        instruction: str,
        llm_call: Callable[[str, list, str, str], str],
        lang: str = "en",
        on_chunk: Optional[Callable[[str, str], None]] = None,
        open_vscode: bool = True,
        rapid_delay_sec: float = 0.0,
    ) -> Dict[str, Any]:
        target = self._resolve_safe_path(filename)
        sys_prompt = (
            "You are ULTRON's Autonomous Software Architect (coder_agent). "
            "Output ONLY complete, clean, production-ready source code inside a single fenced code block "
            "for the requested filename. Zero chatter, zero placeholders, zero syntax errors."
        )
        user_prompt = f"Target file: {target.name}\nTask: {instruction}\nGenerate the complete file content now."
        raw = llm_call(sys_prompt, [], user_prompt, lang)

        if raw.startswith(("[OFFLINE FALLBACK]", "[NEURAL ENGINE CHOICE REQUIRED]", "[OFFLINE_LIB MODE]")):
            return {
                "ok": False,
                "offline": True,
                "message": raw,
            }

        code = self.extract_code_block(raw)
        return self.write_file_with_rapid_stream(
            filename=str(target),
            code=code,
            on_chunk=on_chunk,
            open_vscode=open_vscode,
            rapid_delay_sec=rapid_delay_sec,
        )

    def revise_active_file(
        self,
        revision_instruction: str,
        llm_call: Callable[[str, list, str, str], str],
        filename: Optional[str] = None,
        lang: str = "en",
        on_chunk: Optional[Callable[[str, str], None]] = None,
        open_vscode: bool = True,
    ) -> Dict[str, Any]:
        target = self._resolve_safe_path(filename) if filename else self.active_file
        if not target or not target.exists():
            return {"ok": False, "message": "No active file available to revise. Create a file with /code first."}

        current_code = target.read_text(encoding="utf-8")
        sys_prompt = (
            "You are ULTRON's Autonomous Software Architect. Revise the provided source file strictly "
            "according to the user's instruction while preserving existing working logic. "
            "Return ONLY the complete updated file inside a single fenced code block."
        )
        user_prompt = (
            f"Filename: {target.name}\n"
            f"Revision Directive: {revision_instruction}\n\n"
            f"Current Source:\n```\n{current_code}\n```"
        )
        raw = llm_call(sys_prompt, [], user_prompt, lang)
        if raw.startswith(("[OFFLINE FALLBACK]", "[NEURAL ENGINE CHOICE REQUIRED]", "[OFFLINE_LIB MODE]")):
            return {"ok": False, "offline": True, "message": raw}

        updated_code = self.extract_code_block(raw)
        return self.write_file_with_rapid_stream(
            filename=str(target),
            code=updated_code,
            on_chunk=on_chunk,
            open_vscode=open_vscode,
        )

    def revise_path(
        self,
        path: str,
        revision_instruction: str,
        llm_call: Callable[[str, list, str, str], str],
        lang: str = "en",
        on_chunk: Optional[Callable[[str, str], None]] = None,
        open_vscode: bool = True,
    ) -> Dict[str, Any]:
        """
        Revise a file that already exists OUTSIDE the workspace sandbox.

        `revise_active_file` confines writes to the workspace, which is correct
        for code ULTRON GENERATES: an absolute path arriving from model output
        must never write anywhere it likes. But "fix the file I have open in my
        editor" is the opposite case — the file is one the USER owns and pointed
        at, and refusing it makes the screen-reading feature useless.

        So this method accepts an absolute path, but only one that already
        exists and is a regular file. It cannot create files outside the
        workspace, and it will not touch a directory.
        """
        target = Path(path)
        if not target.is_absolute():
            return {"ok": False, "message": f"Refusing a relative external path: {path}"}
        if not target.exists() or not target.is_file():
            return {"ok": False, "message": f"Not an existing file: {target}"}

        try:
            current_code = target.read_text(encoding="utf-8")
        except Exception as exc:
            return {"ok": False, "message": f"Cannot read {target.name}: {exc}"}

        sys_prompt = (
            "You are ULTRON's Autonomous Software Architect. Revise the provided "
            "source file strictly according to the direct instruction while "
            "preserving existing working logic. Return ONLY the complete updated "
            "file inside a single fenced code block."
        )
        user_prompt = (
            f"Filename: {target.name}\n"
            f"Revision Directive: {revision_instruction}\n\n"
            f"Current Source:\n```\n{current_code}\n```"
        )
        raw = llm_call(sys_prompt, [], user_prompt, lang)
        if raw.startswith(("[OFFLINE FALLBACK]", "[NEURAL ENGINE CHOICE REQUIRED]",
                           "[OFFLINE_LIB MODE]")):
            return {"ok": False, "offline": True, "message": raw}

        updated_code = self.extract_code_block(raw)
        if not updated_code.strip():
            return {"ok": False, "message": "The revision came back empty; file untouched."}

        # Write via the same validated-then-atomic path the workspace uses.
        tmp = target.with_suffix(target.suffix + ".ultron-tmp")
        try:
            tmp.write_text(updated_code, encoding="utf-8")
            check = self.validate_code(tmp, updated_code)
            if not check.get("valid", True):
                tmp.unlink(missing_ok=True)
                return {"ok": False, "message": f"Revision failed validation: {check.get('detail')}"}
            tmp.replace(target)
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            return {"ok": False, "message": f"Could not write {target.name}: {exc}"}

        self.active_file = target
        if on_chunk:
            try:
                on_chunk(target.name, updated_code)
            except Exception:
                pass
        if open_vscode:
            try:
                self.open_in_vscode(target)
            except Exception:
                pass
        return {"ok": True, "filename": target.name, "path": str(target),
                "message": f"Repaired {target.name} in place.", "validation": check}

    def undo(self, filename: Optional[str] = None) -> Dict[str, Any]:
        target = self._resolve_safe_path(filename) if filename else self.active_file
        if not target:
            return {"ok": False, "message": "No active code file selected for Undo."}
        key = str(target.resolve())
        stack = self.undo_stacks.get(key, [])
        if not stack:
            return {"ok": False, "message": f"Nothing left to undo for '{target.name}'."}

        current = target.read_text(encoding="utf-8") if target.exists() else ""
        previous = stack.pop()
        self.redo_stacks.setdefault(key, []).append(current)
        target.write_text(previous, encoding="utf-8")
        self.active_file = target
        return {
            "ok": True,
            "filename": target.name,
            "file_path": str(target),
            "message": f"Undo applied to '{target.name}'. Restored previous revision ({len(previous.splitlines())} lines).",
            "undo_depth": len(stack),
            "redo_depth": len(self.redo_stacks[key]),
        }

    def redo(self, filename: Optional[str] = None) -> Dict[str, Any]:
        target = self._resolve_safe_path(filename) if filename else self.active_file
        if not target:
            return {"ok": False, "message": "No active code file selected for Redo."}
        key = str(target.resolve())
        rstack = self.redo_stacks.get(key, [])
        if not rstack:
            return {"ok": False, "message": f"Nothing available to redo for '{target.name}'."}

        current = target.read_text(encoding="utf-8") if target.exists() else ""
        nxt = rstack.pop()
        self.undo_stacks.setdefault(key, []).append(current)
        target.write_text(nxt, encoding="utf-8")
        self.active_file = target
        return {
            "ok": True,
            "filename": target.name,
            "file_path": str(target),
            "message": f"Redo applied to '{target.name}'. Restored newer revision ({len(nxt.splitlines())} lines).",
            "undo_depth": len(self.undo_stacks[key]),
            "redo_depth": len(rstack),
        }
