<div align="center">

# ⚡ ULTRON v2 — NEON HIGH Edition

<img width="2720" height="1530" alt="ULTRON NEON HIGH" src="https://github.com/user-attachments/assets/62cd4fdf-79bd-4aea-b007-3213acd71288" />

**A pure-Python, JARVIS-grade autonomous desktop intelligence.**
*Voice-first • Self-learning memory • 60 FPS holographic HUD • Real file & screen agents • Full PC control*

[![Version](https://img.shields.io/badge/Release-v2.0.0-A855F7?style=for-the-badge)](https://github.com)
[![Edition](https://img.shields.io/badge/Mode-NEON%20HIGH-22D3EE?style=for-the-badge)](https://github.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/Desktop%20HUD-PySide6%20Native-10B981?style=for-the-badge)](https://doc.qt.io/qtforpython-6/)
[![License: MIT](https://img.shields.io/badge/License-MIT-FACC15?style=for-the-badge)](LICENSE)

</div>

---

## What ULTRON is

ULTRON is a **native Python desktop AI assistant** — no browser tabs, no Electron
bloat, no cloud lock-in. It boots straight onto your screen with a holographic
red HUD, talks to you with a two-way voice loop, remembers what you tell it in a
self-learning SQLite memory, and can actually *do things*: launch programs,
read and repair code on your screen, move the mouse, type, run scripts, scan
folders, and execute PC commands behind a safety gate.

Every claim below is implemented, tested, and shipped in this release.

---

## ✨ Feature Highlights

### 🧠 The AI brain — three layers, always working
- **Layer 1 — Offline library (0 ms, no key needed).** A 100-entry instant-response
  bank plus a curated everyday Q&A library. ULTRON answers instantly even with
  no API key and no internet.
- **Layer 2 — Offline engine.** Optional native GGUF inference. Degrades
  gracefully to Layer 1 when not installed.
- **Layer 3 — Cloud brain (optional).** NVIDIA NIM (priority 1), plus any
  OpenAI-compatible provider (Gemini, DeepSeek, Qwen, ClassAI…). Configure a key
  and ULTRON uses it; without one, everything above still works.
- ULTRON **never** names the model, provider or backend it used, and never takes
  credit for a creator. It just answers.
- **Short, dense replies by default.** One or two sentences, or a tight list.
  No preamble, no narration, no restating the question.

### 🖤 A living face with a red reactive ring
- The **mouth face asset is the primary visual**, small and slightly transparent,
  with a live equaliser layered on top (clipped to the face silhouette — never a
  rectangle).
- **9 holographic states** — ONLINE → ANGRY, IRRITATED, LISTENING, THINKING,
  SPEAKING, LEARNING, SCANNING, LOCKDOWN — each with its **own red-based palette**.
  Warm copper and amber accents keep the ring vivid and never boring, while
  staying deliberately **out of rainbow territory** (measured hue span < 150°).
- Speech flash masked to the face alpha, mouth bloom that brightens when talking,
  cursor parallax eyes, orbiting particles, and a live malware radar ring.

### 🖥️ The Agent Desk — three specialists that actually work
The centrepiece of this release. ULTRON now has dedicated agents, each owning one
domain, dispatched automatically from plain language (English or Indonesian):

**File Agent** (`/files`, `/scan`, `/find`)
- `scan <path>` — list a folder with a count per file kind (python, docs, images…)
- `find <name>` — locate a file anywhere under a root, pruning caches and
  `node_modules` so results arrive in milliseconds
- `tree <path>` — an indented directory outline
- `open <path>` — open with the default app
- `run <path>` — execute Python (in the current venv), `.bat`, `.cmd`, `.ps1`,
  `.sh`, and binaries — **and refuses to run anything else** (a `.txt` never
  reaches a shell)
- `info <path>` — size, modified time, kind

**Screen Agent** (`/screen`)
- While minimised, ULTRON **keeps a fresh capture** of what you were looking at.
- `read the code on screen` — read the visible code. It is honest about *how*:
  - it detects the open editor from the window title,
  - **reads the real file from disk** (the strongest path — exact source, not a
    lossy screenshot),
  - and says so plainly when local OCR is unavailable instead of guessing.
- `fix the code on my screen` — hands the discovered file to the code agent,
  repairs it **in place**, validates it, and opens it in your VS Code.

**Input Agent** (`/mouse`, `/type`, `/key`)
- `move <x> <y>`, `click <x> <y> [right] [double]`, `scroll <n>` — real pointer
  control (`klik kanan` works too)
- `type <text>` — types literal text into the focused window, Unicode-safe
- `press <combo>` — `ctrl+s`, `alt+tab`, `win+r`, `enter`, function keys…
- Built on ctypes/win32, so it works with **no extra package installed**.

### 🚀 Instantly launches any program — via the Start Menu
- At startup ULTRON **scans your Windows Start Menu once** (typically ~168
  programs in ~66 ms) and caches it, so every later launch is an in-memory lookup.
- **Start Menu is the first choice**, because it is the same list Windows' own
  search uses: no PATH quirks, no registry indirection.
- A trustworthiness filter stops fuzzy matches from launching the *wrong* program
  (it rejects `cmd` → *Git CMD* and `vscode` → an unrelated editor, and accepts
  `cmd` → *Command Prompt*, `vscode` → *Visual Studio Code*).
- Built-ins without shortcuts (Calculator, Notepad, Paint, Settings) fall through
  to PATH / registry / URI and still open correctly.

### 🎙️ Voice-first, bilingual
- Two-way voice loop with offline TTS and microphone STT.
- **English is the default persona** (cold, precise, ruthless), and Indonesian is
  fully understood and answered in kind including text-speak and half sentences.
- Live lip-sync mouth levels, hands-free conversation loop, and a clap-to-wake
  trigger.

### 🧬 Self-learning memory
- SQLite-backed long-term memory of preferences, directives, and taught facts.
- Personal knowledge teaching (`/teach`, `/like`, `/dislike`).
- Recalls past directives **only when you actually ask about the past**, and
  never quotes timestamps back at you.

### 🛡️ Full PC control behind a Sandbox Guard
- Volume, media, task manager, apps, URLs, clipboard, and verified terminal
  commands — every high-risk action passes a **confirmation gate** with varied
  "are you sure?" phrasing rather than firing blindly.

### 🪟 Tray life & ambient awareness
- **Minimising parks ULTRON in the system tray** (double-click to restore) while
  voice, gestures, alarms and the screen agent keep running.
- Cursor-hide and 5-second screensaver side-blur modes keep the HUD out of your
  way while you work.

### 🎛️ Remote AI control
- A connected AI can drive a **curated allow-list of ULTRON actions** — a
  controlled remote, not a blank cheque.

### 📦 23 integrated core modules
`memory_core`, `window_manager`, `alarm_watcher`, `ambient_watch`,
`writing_studio`, `form_assistant`, `tutor_solver`, `screen_recorder`,
`vault_backup`, `ai_installer`, `dev_lab`, `login_assistant`, `gesture_hub`,
`clap_wake`, `ocr_reader`, `game_assist`, `voice_engine`, `vision_watch`,
`doctor_lab`, `updater_lab`, **`file_agent_module`**, **`screen_agent_module`**,
**`input_agent_module`**.

---

## 🚀 Quick Start

### 1. Install (silent, self-healing)
```bash
# Windows
install.bat

# Linux / macOS
./install.sh
```
The installer creates every runtime folder first, then a `.venv`, installs each
dependency **one package at a time** so a single unavailable wheel degrades one
feature instead of blocking boot, downloads the gesture model, and writes your
`.env` template. On later runs it is a near-instant no-op. Every install is
logged to `reports/install.log`.

You can re-run the dependency repair at any time:
```bash
python main.py --install-deps
```

### 2. Launch the HUD
```bash
run_ultron.bat      # Windows, uses .venv automatically
python main.py      # any platform
```
No display? Run headless:
```bash
python main.py --cli
```

### 3. (Optional) Give it a cloud brain
Copy `.env.example` to `.env` and add a key:
```env
NVIDIA_API_KEY=your_key_here
# or any OpenAI-compatible provider:
# GEMINI_API_KEY=...
```
ULTRON works fully offline without this. With it, answers get broader.

---

## 🗣️ Try it

Say or type any of these:

| You say | What happens |
|---|---|
| `read the code on screen` | Screen agent finds the open file and reads it |
| `fix the code on my screen` | Repairs it in place, validates, opens in VS Code |
| `scan my Documents folder` | File agent lists it with counts by type |
| `find main.py` | Locates the file on disk |
| `run build.py` | Executes it in the venv and reports the output |
| `open spotify` / `buka calculator` | Launches via the Start Menu index |
| `click 400 300` / `klik kanan` | Real pointer click |
| `type hello world` | Types into the focused window |
| `screen capture` | Saves a screenshot to `captures/` |
| `teach kopi \| black coffee, no sugar` | Stores a fact in memory |
| `/library` | Reports the offline response bank status |
| `/doctor check` | Health report for every module and folder |

---

## 🖥️ Commands reference

```
/files scan <path>      list a folder with type counts
/files find <name>      locate a file under your home / project
/files tree <path>      directory outline
/files open <path>      open with the default application
/files run <script>     execute a .py/.bat/.ps1/.sh/binary
/files info <path>      size, modified time, kind

/screen look            what code is visible, and how it was read
/screen read            print the code the screen agent found
/screen capture         save a screenshot to captures/

/mouse pos              where the pointer is
/mouse move <x> <y>     move the pointer
/mouse click [x y] [right] [double]
/mouse scroll <n>

/type <text>            type into the focused window
/key <combo>            e.g. ctrl+s, alt+tab, win+r

/fix, /fix <file>       repair the active file
/code <file> <goal>     generate a new file
/vscode                 open the active file in VS Code
/library                offline response bank status
/doctor check           full health report
```

---

## 🧪 Verification

```bash
# Full test suite (needs a .venv with the core deps)
python -m unittest discover -s tests -p "test_*.py"

# Built-in self-test: every module, every plugin, every command
python main.py --self-test
```

The self-test prints one line per core module and finishes with
`SELF-TEST PASSED: 23 core modules OK`, plus the plugin and command counts.

---

## 🗂️ Project layout

```
main.py                 entry point (HUD / --cli / --self-test / --install-deps)
install.bat / .sh       silent, per-package installer
core/engine/            the brains
  router_engine.py        intent routing + the Agent Desk + system prompt
  language_model.py       language detection, completion, clarify
  ai_providers.py         three-layer AI routing (offline → cloud)
  wicked_library.py       0 ms offline response bank
  memory_manager.py       self-learning SQLite memory
  neon_engine.py          9-state visual palette (all red-based)
  system_scanner.py       Start Menu index + app launching
  desktop_control.py      real mouse / keyboard / window / capture (win32)
  file_agent.py           scan / find / tree / open / run
  screen_agent.py         read on-screen code, repair in place
  code_studio.py          generate, validate, revise, undo/redo
  sandbox_guard.py        confirmation gate for risky actions
core/modules/           23 loadable capability modules
desktop_ui/             PySide6 HUD, face renderer, voice pipeline
tests/                  the full test suite
assets/                 face art, gesture model
```

---

## 🎯 Design principles

1. **Honest over optimistic.** If ULTRON could not read the screen, run the
   script, or launch the app, it says exactly that — it never fakes success.
2. **Works offline first.** No key, no internet, no problem — the offline library
   answers and every local agent still runs.
3. **One place per rule.** One desktop-control layer holds every safety rule; one
   Start Menu index serves every launch; one trustworthiness filter guards it.
4. **Act, don't narrate.** It does the thing and reports a line, instead of
   explaining how it would do the thing.

---

## 📄 License

MIT — see [LICENSE](LICENSE).
